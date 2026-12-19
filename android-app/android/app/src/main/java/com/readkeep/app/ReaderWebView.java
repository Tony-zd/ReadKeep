package com.readkeep.app;

import android.content.Context;
import android.util.AttributeSet;
import android.view.ActionMode;

import com.getcapacitor.CapacitorWebView;

/**
 * 阅读器专用 WebView。
 *
 * 系统文本选择菜单由 WebView 内部调用 startActionMode 拉起；
 * 在 View 层返回 null 才能阻止它创建，同时保留 DOM 选区。
 * 标志由 JS 桥接控制，仅阅读器正文处于有效选区时置位。
 */
public class ReaderWebView extends CapacitorWebView {
    private volatile boolean selectionMenuSuppressed = false;

    public ReaderWebView(Context context, AttributeSet attrs) {
        super(context, attrs);
    }

    public void setSelectionMenuSuppressed(boolean suppressed) {
        this.selectionMenuSuppressed = suppressed;
    }

    @Override
    public ActionMode startActionMode(ActionMode.Callback callback) {
        if (selectionMenuSuppressed) return null;
        return super.startActionMode(callback);
    }

    @Override
    public ActionMode startActionMode(ActionMode.Callback callback, int type) {
        if (selectionMenuSuppressed) return null;
        return super.startActionMode(callback, type);
    }
}
