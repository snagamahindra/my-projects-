package ui;

import db.DatabaseConnection;
import javax.swing.*;
import java.awt.*;
import java.awt.event.ActionEvent;
import java.sql.*;

public class Dashboard extends JFrame {

    private String realName = "User";  // will be loaded from DB

    public Dashboard(String username) {
        // Load real name from database
        loadNameFromDatabase(username);

        setTitle("Dashboard - " + realName);
        setSize(1100, 700);
        setLocationRelativeTo(null);
        setDefaultCloseOperation(EXIT_ON_CLOSE);
        setLayout(new BorderLayout());

        // ============================
        // HEADER PANEL (Top Navbar)
        // ============================
        JPanel header = new JPanel(new BorderLayout());
        header.setBackground(new Color(30, 136, 229));
        header.setBorder(BorderFactory.createEmptyBorder(10, 15, 10, 15));

        // LEFT — Name (NOT username)
        JLabel userLabel = new JLabel("Welcome, " + realName + "!");
        userLabel.setFont(new Font("SansSerif", Font.BOLD, 18));
        userLabel.setForeground(Color.WHITE);
        header.add(userLabel, BorderLayout.WEST);

        // CENTER — Navigation Buttons Panel
        JPanel navPanel = new JPanel(new FlowLayout(FlowLayout.CENTER, 20, 5));
        navPanel.setOpaque(false);

        JButton homeBtn = createColoredButton("Home", new Color(33, 150, 243));           // Blue
        JButton profileBtn = createColoredButton("Profile", new Color(156, 39, 176));     // Purple
        JButton lowRiskBtn = createColoredButton("Low Risk", new Color(76, 175, 80));     // Green
        JButton mediumRiskBtn = createColoredButton("Medium Risk", new Color(255, 152, 0)); // Orange
        JButton highRiskBtn = createColoredButton("High Risk", new Color(244, 67, 54));   // Red

        navPanel.add(homeBtn);
        navPanel.add(profileBtn);
        navPanel.add(lowRiskBtn);
        navPanel.add(mediumRiskBtn);
        navPanel.add(highRiskBtn);

        header.add(navPanel, BorderLayout.CENTER);

        // RIGHT — Logout
        JButton logoutButton = new JButton("Logout");
        logoutButton.setFont(new Font("SansSerif", Font.BOLD, 14));
        logoutButton.setBackground(new Color(198, 40, 40));
        logoutButton.setForeground(Color.WHITE);
        logoutButton.setFocusPainted(false);
        logoutButton.setPreferredSize(new Dimension(110, 35));

        logoutButton.addActionListener((ActionEvent e) -> {
            int result = JOptionPane.showConfirmDialog(
                    this,
                    "Are you sure you want to logout?",
                    "Logout Confirmation",
                    JOptionPane.YES_NO_OPTION
            );
            if (result == JOptionPane.YES_OPTION) {
                dispose();
                new LoginPage().setVisible(true);
            }
        });

        header.add(logoutButton, BorderLayout.EAST);
        add(header, BorderLayout.NORTH);

        // MAIN CONTENT PANEL
        JPanel contentPanel = new JPanel(new CardLayout());
        contentPanel.add(new HomePage(username), "Home");
        contentPanel.add(new ProfilePanel(username), "Profile");
        contentPanel.add(new LowRiskPanel(username), "Low Risk");
        contentPanel.add(new MediumRiskPanel(username), "Medium Risk");
        contentPanel.add(new HighRiskPanel(username), "High Risk");

        add(contentPanel, BorderLayout.CENTER);

        // BUTTON ACTIONS
        homeBtn.addActionListener(e -> switchPanel(contentPanel, "Home"));
        profileBtn.addActionListener(e -> switchPanel(contentPanel, "Profile"));
        lowRiskBtn.addActionListener(e -> switchPanel(contentPanel, "Low Risk"));
        mediumRiskBtn.addActionListener(e -> switchPanel(contentPanel, "Medium Risk"));
        highRiskBtn.addActionListener(e -> switchPanel(contentPanel, "High Risk"));

        // Default panel
        ((CardLayout) contentPanel.getLayout()).show(contentPanel, "Home");
    }

    // ============================
    // LOAD NAME FROM DATABASE
    // ============================
    private void loadNameFromDatabase(String username) {
        String sql = "SELECT name FROM users WHERE username = ? LIMIT 1";

        try (Connection con = DatabaseConnection.getConnection();
             PreparedStatement pst = con.prepareStatement(sql)) {

            pst.setString(1, username.trim());

            ResultSet rs = pst.executeQuery();
            if (rs.next()) {
                String name = rs.getString("name");
                if (name != null && !name.isBlank()) {
                    realName = name;
                }
            }

        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    // ============================
    // COLORED BUTTON CREATOR
    // ============================
    private JButton createColoredButton(String text, Color color) {
        JButton btn = new JButton(text);
        btn.setFont(new Font("SansSerif", Font.BOLD, 14));
        btn.setForeground(Color.WHITE);
        btn.setBackground(color);
        btn.setFocusPainted(false);
        btn.setPreferredSize(new Dimension(140, 35));
        btn.setBorder(BorderFactory.createEmptyBorder(5, 15, 5, 15));
        btn.setCursor(new Cursor(Cursor.HAND_CURSOR));
        return btn;
    }

    // ============================
    // PANEL SWITCHING
    // ============================
    private void switchPanel(JPanel container, String name) {
        CardLayout cl = (CardLayout) container.getLayout();
        cl.show(container, name);
    }
}
