package com.readkeep.app;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;

import androidx.activity.OnBackPressedCallback;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeActivity;

/**
 * Capacitor 宿主。
 *
 * 系统文本选择菜单（复制/分享/翻译）是 WebView 原生 ActionMode，
 * Web 层无法覆盖。这里通过 JS 桥接把「阅读器正文选区有效」状态传给
 * ReaderWebView，由 View 层拦截 startActionMode，阻止系统菜单创建。
 * 选区保留，标注动作由 Web 层 .hlmenu 提供。
 */
public class MainActivity extends BridgeActivity {
    private volatile ReaderWebView readerWebView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        final Bridge bridge = getBridge();
        if (bridge == null || bridge.getWebView() == null) return;

        if (bridge.getWebView() instanceof ReaderWebView) {
            readerWebView = (ReaderWebView) bridge.getWebView();
        }
        bridge.getWebView().addJavascriptInterface(new SelectionBridge(), "ReadKeepNative");
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                handleSystemBack();
            }
        });
    }

    /** 系统返回键：先让 Web 层关闭覆盖层/返回到书柜，未处理才退出应用。 */
    private void handleSystemBack() {
        final Bridge bridge = getBridge();
        final WebView webView = bridge != null ? bridge.getWebView() : null;
        if (webView == null) {
            finish();
            return;
        }
        webView.evaluateJavascript(
            "(function(){try{return !!(window.APP&&window.APP.handleBack&&window.APP.handleBack())}catch(e){return false}})()",
            value -> {
                if (!"true".equals(value)) {
                    finish();
                }
            }
        );
    }

    /** 由 Web 层调用，作用域严格限定在阅读器正文选区。 */
    public final class SelectionBridge {
        @JavascriptInterface
        public void setReaderSelectionActive(boolean active) {
            final ReaderWebView webView = readerWebView;
            if (webView != null) webView.setSelectionMenuSuppressed(active);
        }

        /** Android WebView 的 env(safe-area-inset-top) 不可靠，直接给 CSS px。 */
        @JavascriptInterface
        public float getStatusBarHeightCss() {
            int resId = getResources().getIdentifier("status_bar_height", "dimen", "android");
            float px = resId > 0 ? getResources().getDimensionPixelSize(resId) : 0f;
            float density = getResources().getDisplayMetrics().density;
            if (px <= 0f) return 28f;
            return px / density;
        }

        /**
         * 导出文件落盘：Android 10+ 写公共下载目录 Download/ReadKeep（MediaStore，无需权限），
         * Android 8/9 回退到应用专属下载目录。返回可展示的保存位置，失败返回 "ERR:原因"。
         */
        @JavascriptInterface
        public String saveFile(String fileName, String mime, String base64Content) {
            String name = sanitizeFileName(fileName);
            String type = (mime == null || mime.trim().isEmpty())
                    ? "application/octet-stream" : mime.trim();
            byte[] data;
            try {
                data = Base64.decode(base64Content == null ? "" : base64Content, Base64.DEFAULT);
            } catch (IllegalArgumentException e) {
                return "ERR:内容编码无效";
            }
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    return saveToDownloads(name, type, data);
                }
                return saveToAppDownloads(name, data);
            } catch (Exception e) {
                return "ERR:" + (e.getMessage() == null ? "写入失败" : e.getMessage());
            }
        }

        private String saveToDownloads(String name, String mime, byte[] data) throws Exception {
            ContentResolver resolver = MainActivity.this.getContentResolver();
            ContentValues values = new ContentValues();
            values.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
            values.put(MediaStore.MediaColumns.MIME_TYPE, mime);
            values.put(MediaStore.MediaColumns.RELATIVE_PATH,
                    Environment.DIRECTORY_DOWNLOADS + "/ReadKeep");
            values.put(MediaStore.MediaColumns.IS_PENDING, 1);
            Uri uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (uri == null) throw new Exception("无法创建下载文件");
            try (OutputStream out = resolver.openOutputStream(uri)) {
                if (out == null) throw new Exception("无法写入下载文件");
                out.write(data);
            }
            ContentValues done = new ContentValues();
            done.put(MediaStore.MediaColumns.IS_PENDING, 0);
            resolver.update(uri, done, null, null);

            String actual = name;
            try (Cursor cursor = resolver.query(uri,
                    new String[]{MediaStore.MediaColumns.DISPLAY_NAME}, null, null, null)) {
                if (cursor != null && cursor.moveToFirst()) {
                    String shown = cursor.getString(0);
                    if (shown != null && !shown.isEmpty()) actual = shown;
                }
            } catch (Exception ignored) {
                // 查询实际文件名失败时沿用传入名称
            }
            return Environment.DIRECTORY_DOWNLOADS + "/ReadKeep/" + actual;
        }

        private String saveToAppDownloads(String name, byte[] data) throws Exception {
            File base = MainActivity.this.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
            if (base == null) base = MainActivity.this.getFilesDir();
            File dir = new File(base, "ReadKeep");
            if (!dir.exists() && !dir.mkdirs()) throw new Exception("无法创建导出目录");
            File file = new File(dir, name);
            try (FileOutputStream fos = new FileOutputStream(file)) {
                fos.write(data);
            }
            return file.getAbsolutePath();
        }

        /**
         * 分享原文链接：拉起系统分享面板（ACTION_SEND chooser）。
         * JavascriptInterface 回调在后台线程，必须切到 UI 线程再启动 Activity。
         * 返回 "OK" 或 "ERR:原因"（同步校验结果；面板拉起结果异步，失败时兜底复制链接）。
         */
        @JavascriptInterface
        public String shareLink(String title, String url) {
            if (url == null || url.trim().isEmpty()) return "ERR:这篇文章没有原文链接";
            final String text = (title == null || title.trim().isEmpty())
                    ? url.trim() : title.trim() + "\n" + url.trim();
            final String pureUrl = url.trim();
            final MainActivity activity = MainActivity.this;
            activity.runOnUiThread(() -> {
                try {
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType("text/plain");
                    send.putExtra(Intent.EXTRA_TEXT, text);
                    activity.startActivity(Intent.createChooser(send, "分享原文链接"));
                } catch (Exception e) {
                    // 分享面板拉起失败（如无分享目标）时兜底：复制链接到剪贴板
                    ClipboardManager cm = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null) {
                        cm.setPrimaryClip(ClipData.newPlainText("ReadKeep", pureUrl));
                    }
                }
            });
            return "OK";
        }

        private String sanitizeFileName(String raw) {
            if (raw == null) return "readkeep-export.txt";
            String name = raw.replaceAll("[\\\\/:*?\"<>|\\r\\n\\t]", "_").trim();
            while (name.startsWith(".")) name = name.substring(1);
            if (name.isEmpty()) name = "readkeep-export.txt";
            if (name.length() > 80) {
                int dot = name.lastIndexOf('.');
                String ext = (dot > 0 && name.length() - dot <= 10) ? name.substring(dot) : "";
                name = name.substring(0, Math.max(1, 80 - ext.length())) + ext;
            }
            return name;
        }
    }
}
