package ui;

import db.DatabaseConnection;
import model.RiskCalculator;

import javax.swing.*;
import java.awt.*;
import java.sql.*;

public class ProfilePanel extends JPanel {

    JTextField nameField, ageField, incomeField, investField, goalField, durationField;
    JTextField debtAmountField;
    JComboBox<String> occupationBox, jobTypeBox, debtBox;
    JButton saveBtn;
    String username;

    boolean isLoading = false;

    // ------- LIMIT CONSTANTS --------
    private static final int MIN_AGE = 18;
    private static final int MAX_AGE = 80;

    private static final int MIN_INCOME = 0;
    private static final int MAX_INCOME = 5_000_000;

    private static final int MIN_INVEST = 0;
    private static final int MAX_INVEST = 10_000_000;

    private static final int MIN_DURATION = 1;
    private static final int MAX_DURATION = 50;

    private static final int MIN_DEBT = 0;
    private static final int MAX_DEBT = 10_000_000;

    public ProfilePanel(String username) {
        this.username = username;

        setLayout(new BorderLayout());
        setBackground(new Color(245, 248, 250));

        JLabel title = new JLabel("User Profile", SwingConstants.CENTER);
        title.setFont(new Font("Segoe UI", Font.BOLD, 26));
        title.setBorder(BorderFactory.createEmptyBorder(20, 0, 20, 0));
        add(title, BorderLayout.NORTH);

        JPanel formPanel = new JPanel(new GridBagLayout());
        formPanel.setBackground(Color.WHITE);
        formPanel.setBorder(BorderFactory.createCompoundBorder(
                BorderFactory.createLineBorder(new Color(200, 200, 200), 1, true),
                BorderFactory.createEmptyBorder(25, 35, 25, 35)
        ));

        GridBagConstraints gc = new GridBagConstraints();
        gc.insets = new Insets(12, 12, 12, 12);
        gc.fill = GridBagConstraints.HORIZONTAL;
        gc.weightx = 1;

        nameField = makeField();
        ageField = makeField();
        incomeField = makeField();
        investField = makeField();
        goalField = makeField();
        durationField = makeField();
        debtAmountField = makeField();

        occupationBox = new JComboBox<>(new String[]{"Job", "Business", "Other"});
        styleCombo(occupationBox);

        jobTypeBox = new JComboBox<>(new String[]{"Public", "Private", "N/A"});
        styleCombo(jobTypeBox);

        debtBox = new JComboBox<>(new String[]{"No", "Yes"});
        styleCombo(debtBox);

        occupationBox.addActionListener(e -> {
            if (isLoading) return;
            String selected = (String) occupationBox.getSelectedItem();
            if ("Business".equals(selected)) {
                jobTypeBox.setEnabled(false);
                jobTypeBox.setSelectedItem("N/A");
            } else {
                jobTypeBox.setEnabled(true);
                if ("N/A".equals(jobTypeBox.getSelectedItem())) {
                    jobTypeBox.setSelectedIndex(0);
                }
            }
        });

        debtBox.addActionListener(e -> {
            if (isLoading) return;
            String selected = (String) debtBox.getSelectedItem();

            if ("No".equals(selected)) {
                debtAmountField.setEnabled(false);
                debtAmountField.setText("0");
            } else {
                debtAmountField.setEnabled(true);
                if ("0".equals(debtAmountField.getText())) {
                    debtAmountField.setText("");
                }
            }
        });

        saveBtn = new JButton("Save / Update Profile");
        saveBtn.setFont(new Font("Segoe UI", Font.BOLD, 16));
        saveBtn.setBackground(new Color(33, 150, 243));
        saveBtn.setForeground(Color.WHITE);
        saveBtn.setBorder(BorderFactory.createEmptyBorder(10, 20, 10, 20));

        addRow(formPanel, gc, 0, "Full Name:", nameField);
        addRow(formPanel, gc, 1, "Age:", ageField);
        addRow(formPanel, gc, 2, "Occupation:", occupationBox);
        addRow(formPanel, gc, 3, "Job Type:", jobTypeBox);
        addRow(formPanel, gc, 4, "Monthly Income:", incomeField);
        addRow(formPanel, gc, 5, "Investment Amount:", investField);
        addRow(formPanel, gc, 6, "Financial Goal:", goalField);
        addRow(formPanel, gc, 7, "Duration (years):", durationField);
        addRow(formPanel, gc, 8, "Has Debt:", debtBox);
        addRow(formPanel, gc, 9, "Debt Amount:", debtAmountField);

        gc.gridx = 0;
        gc.gridy = 10;
        gc.gridwidth = 2;
        gc.anchor = GridBagConstraints.CENTER;
        formPanel.add(saveBtn, gc);

        JScrollPane scrollPane = new JScrollPane(formPanel);
        add(scrollPane, BorderLayout.CENTER);

        loadProfile();
        saveBtn.addActionListener(e -> saveProfile());
    }

    private JTextField makeField() {
        JTextField tf = new JTextField();
        tf.setFont(new Font("Segoe UI", Font.PLAIN, 15));
        tf.setBorder(BorderFactory.createCompoundBorder(
                BorderFactory.createLineBorder(new Color(200, 200, 200), 1, true),
                BorderFactory.createEmptyBorder(8, 10, 8, 10)
        ));
        return tf;
    }

    private void styleCombo(JComboBox<String> combo) {
        combo.setFont(new Font("Segoe UI", Font.PLAIN, 15));
        combo.setBackground(Color.WHITE);
    }

    private void addRow(JPanel panel, GridBagConstraints gc, int row, String label, JComponent field) {
        gc.gridx = 0;
        gc.gridy = row;
        gc.weightx = 0.3;
        JLabel lbl = new JLabel(label);
        lbl.setFont(new Font("Segoe UI", Font.BOLD, 15));
        panel.add(lbl, gc);

        gc.gridx = 1;
        gc.weightx = 0.7;
        panel.add(field, gc);
    }

    // ================= LOAD PROFILE (FIXED & NULL-SAFE) =================
    private void loadProfile() {
        isLoading = true;

        try (Connection con = DatabaseConnection.getConnection()) {
            PreparedStatement ps = con.prepareStatement("SELECT * FROM users WHERE username=?");
            ps.setString(1, username);
            ResultSet rs = ps.executeQuery();

            if (rs.next()) {

                nameField.setText(rs.getString("name"));
                ageField.setText(String.valueOf(rs.getInt("age")));
                incomeField.setText(String.valueOf(rs.getInt("monthlyIncome")));
                investField.setText(String.valueOf(rs.getInt("investAmount")));
                goalField.setText(rs.getString("goal"));
                durationField.setText(String.valueOf(rs.getInt("duration")));
                debtAmountField.setText(String.valueOf(rs.getInt("debtAmount")));

                // -------- NULL SAFE VALUES --------
                String occupation = rs.getString("occupation");
                if (occupation == null) occupation = "Job";

                String jobType = rs.getString("jobType");
                if (jobType == null) jobType = "Public";

                String hasDebt = rs.getString("hasDebt");
                if (hasDebt == null) hasDebt = "No";

                // -------- APPLY TO UI --------
                occupationBox.setSelectedItem(occupation);
                jobTypeBox.setSelectedItem(jobType);
                debtBox.setSelectedItem(hasDebt);

                // -------- APPLY CONDITIONS SAFELY --------
                if ("Business".equals(occupation)) {
                    jobTypeBox.setEnabled(false);
                } else {
                    jobTypeBox.setEnabled(true);
                }

                if ("No".equals(hasDebt)) {
                    debtAmountField.setEnabled(false);
                } else {
                    debtAmountField.setEnabled(true);
                }
            }

        } catch (SQLException e) {
            e.printStackTrace();
        }

        isLoading = false;
    }

    // ================= SAVE PROFILE =================
// ================= SAVE PROFILE =================
    private void saveProfile() {

        // NAME
        String name = nameField.getText().trim();
        if (name.isEmpty()) {
            JOptionPane.showMessageDialog(this, "Please enter your full name.");
            return;
        }

        // AGE
        int age;
        try {
            age = Integer.parseInt(ageField.getText().trim());
            if (age < MIN_AGE || age > MAX_AGE) {
                JOptionPane.showMessageDialog(this, "Age must be between " + MIN_AGE + " and " + MAX_AGE + ".");
                return;
            }
        } catch (Exception ex) {
            JOptionPane.showMessageDialog(this, "Please enter a valid integer age.");
            return;
        }

        // MONTHLY INCOME
        int income;
        try {
            income = Integer.parseInt(incomeField.getText().trim());
            if (income < MIN_INCOME || income > MAX_INCOME) {
                JOptionPane.showMessageDialog(this, "Monthly Income must be between " + MIN_INCOME + " and " + MAX_INCOME + ".");
                return;
            }
        } catch (Exception ex) {
            JOptionPane.showMessageDialog(this, "Please enter a valid Monthly Income.");
            return;
        }

        // INVESTMENT AMOUNT
        int invest;
        try {
            invest = Integer.parseInt(investField.getText().trim());
            if (invest < MIN_INVEST || invest > MAX_INVEST) {
                JOptionPane.showMessageDialog(this, "Investment Amount must be between " + MIN_INVEST + " and " + MAX_INVEST + ".");
                return;
            }
        } catch (Exception ex) {
            JOptionPane.showMessageDialog(this, "Please enter a valid Investment Amount.");
            return;
        }

        // ---------- NEW RULE 1 ----------
        // Investment cannot be higher than income
        if (invest > income) {
            JOptionPane.showMessageDialog(this,
                    "Investment Amount cannot be higher than Monthly Income!",
                    "Invalid Investment",
                    JOptionPane.ERROR_MESSAGE
            );
            return;
        }

        // DURATION
        int duration;
        try {
            duration = Integer.parseInt(durationField.getText().trim());
            if (duration < MIN_DURATION || duration > MAX_DURATION) {
                JOptionPane.showMessageDialog(this, "Duration must be between " + MIN_DURATION + " and " + MAX_DURATION + ".");
                return;
            }
        } catch (Exception ex) {
            JOptionPane.showMessageDialog(this, "Please enter a valid Duration.");
            return;
        }

        // DEBT
        String hasDebt = debtBox.getSelectedItem().toString();
        int debtAmount = 0;

        if ("Yes".equals(hasDebt)) {
            try {
                debtAmount = Integer.parseInt(debtAmountField.getText().trim());
                if (debtAmount < MIN_DEBT || debtAmount > MAX_DEBT) {
                    JOptionPane.showMessageDialog(this, "Debt Amount must be between " + MIN_DEBT + " and " + MAX_DEBT + ".");
                    return;
                }
            } catch (Exception ex) {
                JOptionPane.showMessageDialog(this, "Please enter a valid Debt Amount.");
                return;
            }
        }

        String occupation = occupationBox.getSelectedItem().toString();
        String jobType = jobTypeBox.getSelectedItem().toString();
        String goal = goalField.getText().trim();

        // INITIAL RISK CALCULATION
        String risk = RiskCalculator.getRiskCategory(
                age, income, invest, duration, jobType, hasDebt, debtAmount
        );

        // ---------- NEW RULE 2 ----------
        // If debt > income OR debt > investment → force low risk
        if (debtAmount > income || debtAmount > invest) {

            JOptionPane.showMessageDialog(this,
                    "Debt amount is higher than Monthly Income or Investment Amount.\n" +
                            "Risk Level automatically changed to LOW RISK!",
                    "High Debt Warning",
                    JOptionPane.WARNING_MESSAGE
            );

            risk = "Low";
        }

        // SAVE TO DB
        try (Connection con = DatabaseConnection.getConnection()) {

            String sql = """
            UPDATE users SET 
                name=?, age=?, occupation=?, jobType=?, 
                monthlyIncome=?, investAmount=?, goal=?, duration=?, 
                riskLevel=?, hasDebt=?, debtAmount=? 
            WHERE username=?
        """;

            PreparedStatement ps = con.prepareStatement(sql);

            ps.setString(1, name);
            ps.setInt(2, age);
            ps.setString(3, occupation);
            ps.setString(4, jobType);
            ps.setInt(5, income);
            ps.setInt(6, invest);
            ps.setString(7, goal);
            ps.setInt(8, duration);
            ps.setString(9, risk);
            ps.setString(10, hasDebt);
            ps.setInt(11, debtAmount);
            ps.setString(12, username);

            ps.executeUpdate();

            JOptionPane.showMessageDialog(this,
                    "Profile Updated Successfully!\nYour New Risk Level: " + risk);

            // Notify any dashboards or panels to refresh data
            UIUpdateNotifier.getInstance().notifyRefresh(username);

        } catch (Exception ex) {
            JOptionPane.showMessageDialog(this, "Error saving profile: " + ex.getMessage());
        }
    }

}
