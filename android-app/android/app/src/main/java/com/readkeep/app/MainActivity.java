package com.readkeep.app;

import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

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
    }
}
