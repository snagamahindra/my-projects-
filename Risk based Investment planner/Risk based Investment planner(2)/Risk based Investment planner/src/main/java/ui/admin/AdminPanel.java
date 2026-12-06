package ui.admin;

import db.DatabaseConnection;
import ui.LoginPage;

import javax.swing.*;
import javax.swing.border.EmptyBorder;
import javax.swing.table.*;
import java.awt.*;
import java.awt.event.*;
import java.sql.*;

public class AdminPanel extends JFrame {

    private JTable userTable;
    private DefaultTableModel tableModel;
    private boolean showPasswords = false;

    public AdminPanel() {

        setTitle("Admin - User Database Viewer");
        setSize(1700, 800);
        setLocationRelativeTo(null);
        setDefaultCloseOperation(JFrame.DISPOSE_ON_CLOSE);
        setLayout(new BorderLayout());
        getContentPane().setBackground(new Color(245, 247, 250));

        askPasswordToView();

        JLabel titleLabel = new JLabel("User Database Records", SwingConstants.CENTER);
        titleLabel.setFont(new Font("Segoe UI", Font.BOLD, 28));
        titleLabel.setBorder(new EmptyBorder(15, 0, 15, 0));
        add(titleLabel, BorderLayout.NORTH);

        String[] columns = {
                "ID", "Name", "Username", "Password",
                "Age", "Occupation", "Job Type",
                "Monthly Income", "Invest Amount",
                "Goal", "Duration", "Risk Level",
                "Has Debt", "Debt Amount", "Delete"
        };

        tableModel = new DefaultTableModel(columns, 0) {
            @Override
            public boolean isCellEditable(int row, int col) {
                return col == 14; // delete button only
            }
        };

        userTable = new JTable(tableModel);
        userTable.setFont(new Font("Segoe UI", Font.PLAIN, 15));
        userTable.setRowHeight(30);
        userTable.getTableHeader().setFont(new Font("Segoe UI", Font.BOLD, 16));

        // IMPORTANT: No auto-resize → full width + scrollbars
        userTable.setAutoResizeMode(JTable.AUTO_RESIZE_OFF);

        // ===== FIXED COLUMN WIDTHS (NEVER SQUEEZE) =====
        int[] columnWidths = {
                80,   // ID
                250,  // Name
                220,  // Username
                250,  // Password
                80,   // Age
                200,  // Occupation
                180,  // Job Type
                200,  // Monthly Income
                200,  // Invest Amount
                200,  // Goal
                150,  // Duration
                200,  // Risk Level
                180,  // Has Debt
                200,  // Debt Amount
                120   // Delete
        };

        for (int i = 0; i < userTable.getColumnCount(); i++) {
            userTable.getColumnModel().getColumn(i).setPreferredWidth(columnWidths[i]);
        }

        // Delete button styling
        userTable.getColumn("Delete").setCellRenderer(new ButtonRenderer());
        userTable.getColumn("Delete").setCellEditor(new ButtonEditor(new JCheckBox()));

        JScrollPane scrollPane = new JScrollPane(
                userTable,
                JScrollPane.VERTICAL_SCROLLBAR_ALWAYS,
                JScrollPane.HORIZONTAL_SCROLLBAR_ALWAYS
        );

        scrollPane.setBorder(new EmptyBorder(10, 10, 10, 10));

        add(scrollPane, BorderLayout.CENTER);

        JPanel bottomPanel = new JPanel(new FlowLayout(FlowLayout.CENTER, 30, 15));
        bottomPanel.setBackground(new Color(245, 247, 250));

        JButton refreshBtn = styledButton("Refresh", new Color(55, 125, 200));
        JButton logoutBtn = styledButton("Logout", new Color(220, 53, 69));

        addHover(refreshBtn, new Color(40, 110, 180), new Color(55, 125, 200));
        addHover(logoutBtn, new Color(200, 40, 50), new Color(220, 53, 69));

        refreshBtn.addActionListener(e -> {
            loadUserData();
            resizeColumnWidth(userTable);
        });

        logoutBtn.addActionListener(e -> logoutAdmin());

        bottomPanel.add(refreshBtn);
        bottomPanel.add(logoutBtn);
        add(bottomPanel, BorderLayout.SOUTH);

        // Load data and adjust columns
        loadUserData();
        resizeColumnWidth(userTable);

        setVisible(true);
    }

    private void askPasswordToView() {
        String input = JOptionPane.showInputDialog(
                this,
                "Enter Admin Password to View User Passwords:",
                "Secure Access",
                JOptionPane.PLAIN_MESSAGE
        );

        if (input != null && input.equalsIgnoreCase("SNM")) {
            showPasswords = true;
            JOptionPane.showMessageDialog(this, "Access Granted!");
        } else {
            showPasswords = false;
            JOptionPane.showMessageDialog(this, "Incorrect password! Passwords will be hidden.");
        }
    }

    private void loadUserData() {
        tableModel.setRowCount(0);

        try (Connection con = DatabaseConnection.getConnection();
             Statement st = con.createStatement();
             ResultSet rs = st.executeQuery("SELECT * FROM users")) {

            while (rs.next()) {
                String passwordDisplay = showPasswords ? rs.getString("password") : "********";

                tableModel.addRow(new Object[]{
                        rs.getInt("id"),
                        rs.getString("name"),
                        rs.getString("username"),
                        passwordDisplay,
                        rs.getInt("age"),
                        rs.getString("occupation"),
                        rs.getString("jobType"),
                        rs.getDouble("monthlyIncome"),
                        rs.getDouble("investAmount"),
                        rs.getString("goal"),
                        rs.getInt("duration"),
                        rs.getString("riskLevel"),
                        rs.getString("hasDebt"),
                        rs.getDouble("debtAmount"),
                        "Delete"
                });
            }

        } catch (Exception e) {
            JOptionPane.showMessageDialog(this, "Error: " + e.getMessage());
        }
    }

    // Auto-expand columns if content is bigger
    private void resizeColumnWidth(JTable table) {
        final TableColumnModel columnModel = table.getColumnModel();
        for (int column = 0; column < table.getColumnCount(); column++) {
            int width = table.getColumnModel().getColumn(column).getPreferredWidth();
            for (int row = 0; row < table.getRowCount(); row++) {
                TableCellRenderer renderer = table.getCellRenderer(row, column);
                Component comp = table.prepareRenderer(renderer, row, column);
                width = Math.max(width, comp.getPreferredSize().width + 20);
            }
            columnModel.getColumn(column).setPreferredWidth(width);
        }
    }

    private void deleteUser(int userId) {
        try (Connection con = DatabaseConnection.getConnection()) {
            PreparedStatement ps = con.prepareStatement("DELETE FROM users WHERE id=?");
            ps.setInt(1, userId);
            ps.executeUpdate();

            JOptionPane.showMessageDialog(this, "User Deleted Successfully!");
            loadUserData();
            resizeColumnWidth(userTable);

        } catch (SQLException e) {
            JOptionPane.showMessageDialog(this, "Delete Failed: " + e.getMessage());
        }
    }

    private void logoutAdmin() {
        dispose();
        new LoginPage().setVisible(true);
    }

    private JButton styledButton(String text, Color color) {
        JButton btn = new JButton(text);
        btn.setPreferredSize(new Dimension(150, 45));
        btn.setFont(new Font("Segoe UI", Font.BOLD, 16));
        btn.setFocusPainted(false);
        btn.setBackground(color);
        btn.setForeground(Color.WHITE);
        btn.setBorder(BorderFactory.createEmptyBorder());
        return btn;
    }

    private void addHover(JButton btn, Color hover, Color normal) {
        btn.addMouseListener(new MouseAdapter() {
            @Override
            public void mouseEntered(MouseEvent e) {
                btn.setBackground(hover);
            }
            @Override
            public void mouseExited(MouseEvent e) {
                btn.setBackground(normal);
            }
        });
    }

    class ButtonRenderer extends JButton implements TableCellRenderer {
        public ButtonRenderer() {
            setOpaque(true);
            setForeground(Color.WHITE);
            setBackground(new Color(220, 53, 69));
        }

        @Override
        public Component getTableCellRendererComponent(
                JTable table, Object value, boolean isSelected,
                boolean hasFocus, int row, int col) {
            setText("Delete");
            return this;
        }
    }

    class ButtonEditor extends DefaultCellEditor {

        protected JButton button;
        private int selectedRow;

        public ButtonEditor(JCheckBox checkBox) {
            super(checkBox);

            button = new JButton("Delete");
            button.setOpaque(true);
            button.setBackground(new Color(220, 53, 69));
            button.setForeground(Color.WHITE);

            button.addActionListener(e -> {
                int id = (int) userTable.getValueAt(selectedRow, 0);

                int confirm = JOptionPane.showConfirmDialog(
                        AdminPanel.this,
                        "Delete user ID: " + id + "?",
                        "Confirm Delete",
                        JOptionPane.YES_NO_OPTION
                );

                if (confirm == JOptionPane.YES_OPTION) deleteUser(id);

                fireEditingStopped();
            });
        }

        @Override
        public Component getTableCellEditorComponent(
                JTable table, Object value, boolean isSelected, int row, int col) {
            selectedRow = row;
            return button;
        }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(AdminPanel::new);
    }
}
