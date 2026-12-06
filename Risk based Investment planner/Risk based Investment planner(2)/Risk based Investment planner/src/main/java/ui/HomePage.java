package ui;

import db.DatabaseConnection;

import javax.swing.*;
import java.awt.*;
import java.sql.*;

public class HomePage extends JPanel implements RefreshListener {

    private JPanel mainPanel;
    private double zoomFactor = 1.0;
    private final String username; // store logged-in username

    // DB Loaded Values
    private String name = "User";
    private int age = 0;
    private String occupation = "";
    private String jobType = "";
    private double monthlyIncome = 0;
    private double investAmount = 0;
    private String goal = "";
    private int duration = 0;
    private String riskLevel = "";
    private String hasDebt = "No";
    private double debtAmount = 0;

    public HomePage(String username) {
        this.username = username;
        // load initial data
        loadUserData(username);

        // register for refresh notifications
        UIUpdateNotifier.getInstance().register(this);

        // build UI (moved from constructor body to a builder)
        buildUI();
    }

    // ===========================
    // Load user data from DB
    // ===========================
    private void loadUserData(String username) {
        try (Connection con = DatabaseConnection.getConnection()) {
            String sql = "SELECT * FROM users WHERE username = ? LIMIT 1";
            PreparedStatement pst = con.prepareStatement(sql);
            pst.setString(1, username);
            ResultSet rs = pst.executeQuery();

            if (rs.next()) {
                name = rs.getString("name");
                age = rs.getInt("age");
                occupation = rs.getString("occupation");
                jobType = rs.getString("jobType");
                monthlyIncome = rs.getDouble("monthlyIncome");
                investAmount = rs.getDouble("investAmount");
                goal = rs.getString("goal");
                duration = rs.getInt("duration");
                riskLevel = rs.getString("riskLevel");
                hasDebt = rs.getString("hasDebt");
                debtAmount = rs.getDouble("debtAmount");
            }

        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    // ===========================
    // Image Panel Wrapper
    // ===========================
    private JPanel createImagePanel(String imagePath, String title) {
        JPanel panel = new JPanel(new BorderLayout());
        panel.setBackground(Color.WHITE);

        JLabel titleLabel = new JLabel(title, SwingConstants.CENTER);
        titleLabel.setFont(new Font("SansSerif", Font.BOLD, 14));

        ImageIcon img = new ImageIcon(imagePath);
        Image scaledImage = img.getImage().getScaledInstance(300, 200, Image.SCALE_SMOOTH);
        JLabel imageLabel = new JLabel(new ImageIcon(scaledImage));

        panel.add(titleLabel, BorderLayout.NORTH);
        panel.add(imageLabel, BorderLayout.CENTER);

        return panel;
    }

    // ===========================
    // Zoom functionality
    // ===========================
    private void adjustZoom(double factor) {
        zoomFactor *= factor;
        zoomFactor = Math.max(0.5, Math.min(zoomFactor, 2.0));

        for (Component comp : mainPanel.getComponents()) {
            scaleComponent(comp, zoomFactor);
        }
        mainPanel.revalidate();
        mainPanel.repaint();
    }

    private void scaleComponent(Component comp, double scale) {
        if (comp instanceof JComponent jComp) {
            Font font = jComp.getFont();
            if (font != null)
                jComp.setFont(font.deriveFont((float) (14 * scale)));

            for (Component child : jComp.getComponents()) {
                scaleComponent(child, scale);
            }
        }
    }

    // Extracted UI build logic (previous constructor UI code placed here)
    private void buildUI() {
        removeAll();
        setLayout(new BorderLayout());
        setBackground(Color.WHITE);

        // ===========================
        // Toolbar (Zoom Buttons)
        // ===========================
        JPanel toolbar = new JPanel(new FlowLayout(FlowLayout.RIGHT, 15, 5));
        toolbar.setBackground(new Color(245, 245, 245));

        JButton zoomInBtn = new JButton("+");
        JButton zoomOutBtn = new JButton("−");

        zoomInBtn.setFont(new Font("SansSerif", Font.BOLD, 18));
        zoomOutBtn.setFont(new Font("SansSerif", Font.BOLD, 18));
        zoomInBtn.setBackground(new Color(40, 167, 69));
        zoomOutBtn.setBackground(new Color(255, 193, 7));
        zoomInBtn.setForeground(Color.WHITE);
        zoomOutBtn.setForeground(Color.WHITE);

        zoomInBtn.addActionListener(e -> adjustZoom(1.1));
        zoomOutBtn.addActionListener(e -> adjustZoom(0.9));

        toolbar.add(new JLabel("Zoom: "));
        toolbar.add(zoomOutBtn);
        toolbar.add(zoomInBtn);
        add(toolbar, BorderLayout.NORTH);

        // ===========================
        // Main Panel
        // ===========================
        mainPanel = new JPanel();
        mainPanel.setLayout(new BoxLayout(mainPanel, BoxLayout.Y_AXIS));
        mainPanel.setBackground(Color.WHITE);
        mainPanel.setBorder(BorderFactory.createEmptyBorder(20, 30, 20, 30));

        // ===========================
        // Header
        // ===========================
        JLabel welcomeLabel = new JLabel("Welcome, " + name + "!", SwingConstants.CENTER);
        welcomeLabel.setFont(new Font("SansSerif", Font.BOLD, 26));
        welcomeLabel.setAlignmentX(Component.CENTER_ALIGNMENT);

        JLabel descLabel = new JLabel(
                "<html><center>Your personalized investment dashboard.<br>" +
                        "Analyze gold, stocks, and mutual funds.</center></html>",
                SwingConstants.CENTER
        );
        descLabel.setFont(new Font("SansSerif", Font.PLAIN, 16));
        descLabel.setAlignmentX(Component.CENTER_ALIGNMENT);

        mainPanel.add(welcomeLabel);
        mainPanel.add(descLabel);
        mainPanel.add(Box.createVerticalStrut(10));

        // ===========================
        // USER DETAILS
        // ===========================
        JTextArea userDetails = new JTextArea();
        userDetails.setEditable(false);
        userDetails.setFont(new Font("SansSerif", Font.PLAIN, 14));
        userDetails.setBackground(new Color(240, 248, 255));
        userDetails.setBorder(BorderFactory.createEmptyBorder(15, 15, 15, 15));

        userDetails.setText(
                "👤 PERSONAL DETAILS\n" +
                        "Name: " + name + "\n" +
                        "Age: " + age + "\n" +
                        "Occupation: " + occupation + "\n" +
                        "Job Type: " + jobType + "\n\n" +

                        "💰 FINANCIAL DETAILS\n" +
                        "Monthly Income: ₹" + monthlyIncome + "\n" +
                        "Investment Amount: ₹" + investAmount + "\n" +
                        "Duration: " + duration + " years\n" +
                        "Goal: " + goal + "\n" +
                        "Risk Level: " + riskLevel + "\n\n" +

                        "📉 DEBT DETAILS\n" +
                        "Has Debt: " + hasDebt + "\n" +
                        "Debt Amount: ₹" + debtAmount + "\n"
        );
        mainPanel.add(userDetails);
        mainPanel.add(Box.createVerticalStrut(20));

        // ===========================
        // IMAGES SECTION (Instead of charts)
        // ===========================
        JPanel imagesPanel = new JPanel(new GridLayout(2, 2, 15, 15));
        imagesPanel.setBackground(Color.WHITE);

        imagesPanel.add(createImagePanel("C:\\\\Users\\\\snaga\\\\OneDrive\\\\Desktop\\\\m.tech\\\\sem 1\\\\java(oops)\\\\java project\\\\Risk based Investment planner(2)\\\\Risk based Investment planner\\\\src\\\\images\\\\ris.png", "Risk"));
        imagesPanel.add(createImagePanel("C:\\\\Users\\\\snaga\\\\OneDrive\\\\Desktop\\\\m.tech\\\\sem 1\\\\java(oops)\\\\java project\\\\Risk based Investment planner(2)\\\\Risk based Investment planner\\\\src\\\\images\\\\gold.jpg", "Gold vs Stocks vs Mutual Funds"));

        imagesPanel.add(createImagePanel("C:\\\\Users\\\\snaga\\\\OneDrive\\\\Desktop\\\\m.tech\\\\sem 1\\\\java(oops)\\\\java project\\\\Risk based Investment planner(2)\\\\Risk based Investment planner\\\\src\\\\images\\\\stock.png", "Returns Distribution"));
        imagesPanel.add(createImagePanel("C:\\\\Users\\\\snaga\\\\OneDrive\\\\Desktop\\\\m.tech\\\\sem 1\\\\java(oops)\\\\java project\\\\Risk based Investment planner(2)\\\\Risk based Investment planner\\\\src\\\\images\\\\img.jpg", "Yearly Growth Trend"));

        mainPanel.add(imagesPanel);
        mainPanel.add(Box.createVerticalStrut(20));

        // ===========================
        // Info Section
        // ===========================
        JTextArea infoArea = new JTextArea("""
                📘 Investment Category Information

                ▪ Gold: Stable asset, long-term hedge against inflation.
                ▪ Stocks: High growth potential but volatile.
                ▪ Mutual Funds: Balanced growth with diversification.

                These 3 assets form a stable portfolio for long-term investing.
                """);
        infoArea.setFont(new Font("SansSerif", Font.PLAIN, 14));
        infoArea.setEditable(false);
        infoArea.setLineWrap(true);
        infoArea.setWrapStyleWord(true);

        mainPanel.add(infoArea);
        mainPanel.add(Box.createVerticalStrut(20));

        JLabel footer = new JLabel("Investment Insights Dashboard © 2025", SwingConstants.CENTER);
        footer.setFont(new Font("SansSerif", Font.ITALIC, 12));
        footer.setForeground(new Color(120, 120, 120));
        footer.setAlignmentX(Component.CENTER_ALIGNMENT);

        mainPanel.add(footer);

        JScrollPane scrollPane = new JScrollPane(mainPanel);
        scrollPane.setVerticalScrollBarPolicy(JScrollPane.VERTICAL_SCROLLBAR_ALWAYS);
        scrollPane.setHorizontalScrollBarPolicy(JScrollPane.HORIZONTAL_SCROLLBAR_ALWAYS);

        add(scrollPane, BorderLayout.CENTER);

        revalidate();
        repaint();
    }

    @Override
    public void refresh(String user) {
        if (user == null || !user.equals(this.username)) return;
        // Reload data and rebuild UI on EDT
        SwingUtilities.invokeLater(() -> {
            loadUserData(username);
            buildUI();
        });
    }
}
