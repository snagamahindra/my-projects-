package ui;

import javax.swing.*;
import java.util.concurrent.CopyOnWriteArrayList;

/**
 * Very small, thread-safe notifier to broadcast refresh events to registered panels.
 */
public class UIUpdateNotifier {

    private static final UIUpdateNotifier INSTANCE = new UIUpdateNotifier();
    private final CopyOnWriteArrayList<RefreshListener> listeners = new CopyOnWriteArrayList<>();

    private UIUpdateNotifier() { }

    public static UIUpdateNotifier getInstance() {
        return INSTANCE;
    }

    public void register(RefreshListener l) {
        if (l != null) listeners.addIfAbsent(l);
    }

    public void unregister(RefreshListener l) {
        listeners.remove(l);
    }

    public void notifyRefresh(String username) {
        for (RefreshListener l : listeners) {
            // ensure UI updates run on EDT
            SwingUtilities.invokeLater(() -> l.refresh(username));
        }
    }
}

