package ui;

import db.DatabaseConnection;
import ui.admin.AdminPanel;

import javax.swing.*;
import java.awt.*;
import java.sql.*;

public class LoginPage extends JFrame {
    private JTextField usernameField;
    private JPasswordField passwordField;

    public LoginPage() {
        setTitle("Login");
        setSize(450, 450);
        setLocationRelativeTo(null);
        setDefaultCloseOperation(EXIT_ON_CLOSE);
        setLayout(new GridBagLayout());

        // Background
        getContentPane().setBackground(new Color(173, 216, 230));

        // Rounded shadow panel
        JPanel shadowPanel = new JPanel() {
            @Override
            protected void paintComponent(Graphics g) {
                super.paintComponent(g);

                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

                g2.setColor(new Color(0, 0, 0, 60));
                g2.fillRoundRect(10, 10, getWidth() - 20, getHeight() - 20, 30, 30);

                g2.setColor(Color.WHITE);
                g2.fillRoundRect(0, 0, getWidth() - 20, getHeight() - 20, 30, 30);
            }
        };
        shadowPanel.setOpaque(false);
        shadowPanel.setLayout(new GridBagLayout());
        shadowPanel.setPreferredSize(new Dimension(350, 380));

        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(10, 10, 10, 10);
        gbc.fill = GridBagConstraints.HORIZONTAL;

        // Logo
        ImageIcon icon = new ImageIcon("assets/login_banner.png");
        JLabel imgLabel = new JLabel(icon);
        gbc.gridx = 0;
        gbc.gridy = 0;
        gbc.gridwidth = 2;
        shadowPanel.add(imgLabel, gbc);

        // Username Label
        JLabel userLabel = new JLabel("Username:");
        userLabel.setFont(new Font("Arial", Font.BOLD, 14));
        gbc.gridy++;
        gbc.gridwidth = 1;
        gbc.anchor = GridBagConstraints.WEST;
        shadowPanel.add(userLabel, gbc);

        // Username Input
        usernameField = new JTextField(15);
        gbc.gridx = 1;
        shadowPanel.add(usernameField, gbc);

        // Password Label
        gbc.gridx = 0;
        gbc.gridy++;
        JLabel passLabel = new JLabel("Password:");
        passLabel.setFont(new Font("Arial", Font.BOLD, 14));
        shadowPanel.add(passLabel, gbc);

        // Password Input
        passwordField = new JPasswordField(15);
        passwordField.setEchoChar('•');
        gbc.gridx = 1;
        shadowPanel.add(passwordField, gbc);

        // Show Password
        JCheckBox showPass = new JCheckBox("Show Password");
        showPass.setBackground(Color.WHITE);
        gbc.gridy++;
        shadowPanel.add(showPass, gbc);

        showPass.addActionListener(e -> {
            passwordField.setEchoChar(showPass.isSelected() ? (char) 0 : '•');
        });

        // ===============================
        // BRIGHTER HOVER NEON BUTTONS
        // ===============================
        JButton loginBtn = new NeonButton("Login",
                new Color(59, 89, 152),
                new Color(120, 150, 255),   // brighter hover
                new Color(40, 60, 120)
        );

        JButton registerBtn = new NeonButton("Register",
                new Color(34, 167, 240),
                new Color(120, 220, 255),  // bright hover
                new Color(20, 140, 220)
        );

        JButton adminBtn = new NeonButton("Admin",
                new Color(255, 99, 71),
                new Color(255, 170, 130),  // bright hover
                new Color(230, 70, 50)
        );

        gbc.gridx = 0;
        gbc.gridy++;
        shadowPanel.add(loginBtn, gbc);

        gbc.gridx = 1;
        shadowPanel.add(registerBtn, gbc);

        gbc.gridx = 0;
        gbc.gridy++;
        gbc.gridwidth = 2;
        shadowPanel.add(adminBtn, gbc);

        add(shadowPanel);

        // EVENTS
        loginBtn.addActionListener(e -> loginUser());

        registerBtn.addActionListener(e -> {
            dispose();
            new RegisterPage().setVisible(true);
        });

        adminBtn.addActionListener(e -> openAdminPanel());
    }

    private void loginUser() {
        String username = usernameField.getText().trim();
        String password = new String(passwordField.getPassword()).trim();

        if (username.isEmpty() || password.isEmpty()) {
            StylishAlert.warning(this, "Please enter both username and password.");
            return;
        }

        try (Connection con = DatabaseConnection.getConnection()) {
            String sql = "SELECT * FROM users WHERE username=? AND password=?";
            PreparedStatement ps = con.prepareStatement(sql);

            ps.setString(1, username);
            ps.setString(2, password);

            ResultSet rs = ps.executeQuery();

            if (rs.next()) {
                StylishAlert.success(this, "Login Successful!");
                dispose();
                new Dashboard(rs.getString("username")).setVisible(true);
            } else {
                StylishAlert.error(this, "Invalid username or password.");
            }

        } catch (SQLException e) {
            StylishAlert.error(this, "Database connection error!");
            e.printStackTrace();
        }
    }

    private void openAdminPanel() {
        String inputPassword = JOptionPane.showInputDialog(this, "Enter Admin Password:", "Admin Access", JOptionPane.PLAIN_MESSAGE);

        if (inputPassword != null) {
            if (inputPassword.equals("mahendra")) {
                StylishAlert.success(this, "Admin Login Successful!");
                dispose();
                new AdminPanel().setVisible(true);
            } else {
                StylishAlert.error(this, "Incorrect admin password!");
            }
        }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new LoginPage().setVisible(true));
    }
}



// ======================================================================
// 🌟 NEON BUTTON – BRIGHT HOVER + GLOW
// ======================================================================
class NeonButton extends JButton {

    private Color normalColor, hoverColor, clickColor;

    public NeonButton(String text, Color normal, Color hover, Color click) {
        super(text);
        this.normalColor = normal;
        this.hoverColor = hover;
        this.clickColor = click;

        setForeground(Color.WHITE);
        setFont(new Font("Arial", Font.BOLD, 15));
        setBorderPainted(false);
        setFocusPainted(false);
        setContentAreaFilled(false);
        setCursor(new Cursor(Cursor.HAND_CURSOR));
        setPreferredSize(new Dimension(140, 42));
        setBackground(normalColor);

        addListeners();
    }

    private void addListeners() {
        addMouseListener(new java.awt.event.MouseAdapter() {

            @Override
            public void mouseEntered(java.awt.event.MouseEvent e) {
                setBackground(hoverColor);
                repaint();
            }

            @Override
            public void mouseExited(java.awt.event.MouseEvent e) {
                setBackground(normalColor);
                repaint();
            }

            @Override
            public void mousePressed(java.awt.event.MouseEvent e) {
                setBackground(clickColor);
                repaint();
            }

            @Override
            public void mouseReleased(java.awt.event.MouseEvent e) {
                setBackground(hoverColor);
                repaint();
            }
        });
    }

    @Override
    protected void paintComponent(Graphics g) {

        Graphics2D g2 = (Graphics2D) g;
        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

        g2.setColor(getBackground());
        g2.fillRoundRect(0, 0, getWidth(), getHeight(), 20, 20);

        // Neon Outer Glow
        g2.setColor(new Color(255, 255, 255, 70));
        g2.setStroke(new BasicStroke(3));
        g2.drawRoundRect(2, 2, getWidth() - 4, getHeight() - 4, 20, 20);

        super.paintComponent(g);
    }
}



// ======================================================================
// 🌟 CUSTOM NEON ALERT POPUPS (ERROR / WARNING / SUCCESS / INFO)
// ======================================================================
class StylishAlert {

    public static void showMessage(Component parent, String message, String title, Color bgColor) {

        JDialog dialog = new JDialog();
        dialog.setTitle(title);
        dialog.setModal(true);
        dialog.setSize(350, 180);
        dialog.setLocationRelativeTo(parent);
        dialog.setUndecorated(true);

        JPanel panel = new JPanel() {
            @Override
            protected void paintComponent(Graphics g) {
                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

                g2.setColor(bgColor);
                g2.fillRoundRect(0, 0, getWidth(), getHeight(), 20, 20);

                g2.setColor(new Color(255, 255, 255, 120));
                g2.setStroke(new BasicStroke(3));
                g2.drawRoundRect(2, 2, getWidth()-4, getHeight()-4, 20, 20);
            }
        };

        panel.setLayout(new BorderLayout());
        panel.setBorder(BorderFactory.createEmptyBorder(20, 20, 20, 20));

        JLabel msgLabel = new JLabel("<html><center>" + message + "</center></html>");
        msgLabel.setFont(new Font("Arial", Font.BOLD, 15));
        msgLabel.setForeground(Color.WHITE);
        msgLabel.setHorizontalAlignment(SwingConstants.CENTER);

        JButton ok = new NeonButton("OK",
                new Color(0,0,0,120),
                new Color(0,0,0,180),
                new Color(0,0,0,200)
        );
        ok.addActionListener(e -> dialog.dispose());

        JPanel bottom = new JPanel();
        bottom.setOpaque(false);
        bottom.add(ok);

        panel.add(msgLabel, BorderLayout.CENTER);
        panel.add(bottom, BorderLayout.SOUTH);

        dialog.setContentPane(panel);
        dialog.setVisible(true);
    }

    public static void error(Component c, String msg) {
        showMessage(c, msg, "Error", new Color(220, 53, 69));
    }

    public static void warning(Component c, String msg) {
        showMessage(c, msg, "Warning", new Color(255, 193, 7));
    }

    public static void success(Component c, String msg) {
        showMessage(c, msg, "Success", new Color(40, 167, 69));
    }

    public static void info(Component c, String msg) {
        showMessage(c, msg, "Info", new Color(0, 123, 255));
    }
}
