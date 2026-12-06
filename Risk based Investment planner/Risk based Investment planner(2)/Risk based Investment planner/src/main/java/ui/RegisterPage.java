package ui;

import db.DatabaseConnection;
import javax.swing.*;
import java.awt.*;
import java.sql.*;

public class RegisterPage extends JFrame {
    private JTextField nameField, usernameField;
    private JPasswordField passwordField;
    private JButton registerBtn, loginBtn;

    public RegisterPage() {
        setTitle("Register");
        setSize(450, 420);
        setLocationRelativeTo(null);
        setDefaultCloseOperation(EXIT_ON_CLOSE);
        setLayout(new GridBagLayout());

        // Background
        getContentPane().setBackground(new Color(173, 216, 230));

        // Rounded drop shadow panel
        JPanel shadowPanel = new JPanel() {
            @Override
            protected void paintComponent(Graphics g) {
                super.paintComponent(g);

                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

                g2.setColor(new Color(0, 0, 0, 50));
                g2.fillRoundRect(10, 10, getWidth() - 20, getHeight() - 20, 30, 30);

                g2.setColor(Color.WHITE);
                g2.fillRoundRect(0, 0, getWidth() - 20, getHeight() - 20, 30, 30);
            }
        };

        shadowPanel.setOpaque(false);
        shadowPanel.setLayout(new GridBagLayout());
        shadowPanel.setPreferredSize(new Dimension(350, 330));

        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(10, 10, 10, 10);
        gbc.fill = GridBagConstraints.HORIZONTAL;

        // Title
        JLabel titleLabel = new JLabel("Create Account");
        titleLabel.setFont(new Font("Arial", Font.BOLD, 18));
        gbc.gridx = 0;
        gbc.gridy = 0;
        gbc.gridwidth = 2;
        shadowPanel.add(titleLabel, gbc);

        gbc.gridwidth = 1;

        // Full Name
        gbc.gridy++;
        gbc.gridx = 0;
        shadowPanel.add(new JLabel("Full Name:"), gbc);

        gbc.gridx = 1;
        nameField = new JTextField();
        shadowPanel.add(nameField, gbc);

        // Username
        gbc.gridy++;
        gbc.gridx = 0;
        shadowPanel.add(new JLabel("Username:"), gbc);

        gbc.gridx = 1;
        usernameField = new JTextField();
        shadowPanel.add(usernameField, gbc);

        // Password
        gbc.gridy++;
        gbc.gridx = 0;
        shadowPanel.add(new JLabel("Password:"), gbc);

        gbc.gridx = 1;
        passwordField = new JPasswordField();
        passwordField.setEchoChar('•');
        shadowPanel.add(passwordField, gbc);

        // Show Password checkbox
        gbc.gridy++;
        gbc.gridx = 1;
        JCheckBox showPass = new JCheckBox("Show Password");
        showPass.setBackground(Color.WHITE);
        shadowPanel.add(showPass, gbc);

        showPass.addActionListener(e -> {
            passwordField.setEchoChar(showPass.isSelected() ? (char) 0 : '•');
        });

        // Neon style buttons
        gbc.gridy++;
        gbc.gridx = 0;
        registerBtn = new NeonButton("Register",
                new Color(0, 123, 255),
                new Color(120, 200, 255),
                new Color(0, 90, 200)
        );
        shadowPanel.add(registerBtn, gbc);

        gbc.gridx = 1;
        loginBtn = new NeonButton("Go to Login",
                new Color(108, 117, 125),
                new Color(180, 190, 200),
                new Color(90, 100, 110)
        );
        shadowPanel.add(loginBtn, gbc);

        add(shadowPanel);

        // EVENTS
        registerBtn.addActionListener(e -> registerUser());

        loginBtn.addActionListener(e -> {
            dispose();
            new LoginPage().setVisible(true);
        });
    }

    // -----------------------------------
    // Registration Logic
    // -----------------------------------
    private void registerUser() {
        String name = nameField.getText().trim();
        String username = usernameField.getText().trim();
        String password = new String(passwordField.getPassword()).trim();

        // Empty fields check
        if (name.isEmpty() || username.isEmpty() || password.isEmpty()) {
            StylishAlert.warning(this, "All fields are required!");
            return;
        }

        // ❌ Full name only numbers
        if (name.matches("\\d+")) {
            StylishAlert.error(this, "Full Name cannot be only numbers!");
            return;
        }

        // ❌ Username only numbers
        if (username.matches("\\d+")) {
            StylishAlert.error(this, "Username cannot be only numbers!");
            return;
        }

        try (Connection con = DatabaseConnection.getConnection()) {
            String sql = "INSERT INTO users(name, username, password) VALUES (?, ?, ?)";
            PreparedStatement ps = con.prepareStatement(sql);

            ps.setString(1, name);
            ps.setString(2, username);
            ps.setString(3, password);

            ps.executeUpdate();

            StylishAlert.success(this, "Registered Successfully!");
            dispose();
            new LoginPage().setVisible(true);

        } catch (SQLException e) {
            StylishAlert.error(this, "Username already exists!");
        }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new RegisterPage().setVisible(true));
    }
}
