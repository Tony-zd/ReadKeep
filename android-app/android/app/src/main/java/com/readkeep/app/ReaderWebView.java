package com.readkeep.app;

import android.content.Context;
import android.util.AttributeSet;
import android.view.ActionMode;
import android.view.Menu;
import android.view.MenuInflater;
import android.view.View;
import android.widget.PopupMenu;

import com.getcapacitor.CapacitorWebView;

/**
 * 阅读器专用 WebView。
 *
 * 系统文本选择菜单由 WebView 内部调用 startActionMode 拉起。
 * 注意：返回 null 会被框架解释为「取消 ActionMode 及其发起的选区」，
 * 导致长按后选区直接消失，根本无法选中文字。
 * 正确做法是返回一个不渲染任何界面的哨兵 ActionMode，既保留选区与手柄，
 * 又不显示系统复制/分享/翻译菜单。
 */
public class ReaderWebView extends CapacitorWebView {
    private volatile boolean selectionMenuSuppressed = false;
    private ActionMode sentinelActionMode;

    public ReaderWebView(Context context, AttributeSet attrs) {
        super(context, attrs);
    }

    public void setSelectionMenuSuppressed(boolean suppressed) {
        this.selectionMenuSuppressed = suppressed;
    }

    @Override
    public ActionMode startActionMode(ActionMode.Callback callback) {
        if (selectionMenuSuppressed) return sentinelActionMode();
        return super.startActionMode(callback);
    }

    @Override
    public ActionMode startActionMode(ActionMode.Callback callback, int type) {
        if (selectionMenuSuppressed) return sentinelActionMode();
        return super.startActionMode(callback, type);
    }

    /**
     * 哨兵 ActionMode：不创建任何窗口/菜单视图。
     * getMenu() 返回真实但永不显示的 Menu，避免 WebView 内部填充菜单时 NPE。
     */
    private ActionMode sentinelActionMode() {
        if (sentinelActionMode == null) {
            final Menu menu = new PopupMenu(getContext(), null).getMenu();
            sentinelActionMode = new ActionMode() {
                @Override public void setTitle(CharSequence title) {}
                @Override public void setTitle(int resId) {}
                @Override public void setSubtitle(CharSequence subtitle) {}
                @Override public void setSubtitle(int resId) {}
                @Override public void setCustomView(View view) {}
                @Override public void invalidate() {}
                @Override public void finish() {}
                @Override public Menu getMenu() { return menu; }
                @Override public CharSequence getTitle() { return null; }
                @Override public CharSequence getSubtitle() { return null; }
                @Override public View getCustomView() { return null; }
                @Override public MenuInflater getMenuInflater() { return new MenuInflater(getContext()); }
            };
        }
        return sentinelActionMode;
    }
}
