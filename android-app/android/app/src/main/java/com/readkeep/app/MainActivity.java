package com.readkeep.app;

import android.os.Bundle;
import android.view.ActionMode;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeActivity;

/**
 * Capacitor 宿主。
 *
 * 问题：Android WebView 选中文字后会拉起系统 ActionMode（复制/分享/翻译…），
 * 这是原生 UI，Web 侧 z-index 无法覆盖。
 *
 * 方案：JS 侧仅在「阅读器正文存在有效选区」时置位 readerSelectionActive；
 * Activity 在该标志为真时拦截 startActionMode*，让系统菜单根本不创建。
 * 选区本身保留，由 Web 层 .hlmenu 提供高亮/批注/复制。
 * 输入框不在阅读器选区链路内，系统复制粘贴菜单不受影响。
 */
public class MainActivity extends BridgeActivity {
    private volatile boolean readerSelectionActive = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        final Bridge bridge = getBridge();
        if (bridge == null) return;
        final WebView webView = bridge.getWebView();
        if (webView == null) return;
        webView.addJavascriptInterface(new SelectionBridge(), "ReadKeepNative");
    }

    /** 由 Web 层调用，作用域严格限定在阅读器正文选区。 */
    public final class SelectionBridge {
        @JavascriptInterface
        public void setReaderSelectionActive(boolean active) {
            readerSelectionActive = active;
        }
    }

    @Override
    public ActionMode startActionMode(ActionMode.Callback callback) {
        if (readerSelectionActive) return null;
        return super.startActionMode(callback);
    }

    @Override
    public ActionMode startActionMode(ActionMode.Callback callback, int type) {
        if (readerSelectionActive) return null;
        return super.startActionMode(callback, type);
    }
}
