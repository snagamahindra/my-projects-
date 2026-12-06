package ui;

import db.DatabaseConnection;
import org.jfree.chart.ChartFactory;
import org.jfree.chart.ChartPanel;
import org.jfree.chart.JFreeChart;
import org.jfree.chart.axis.NumberAxis;
import org.jfree.chart.plot.CategoryPlot;
import org.jfree.chart.plot.PlotOrientation;
import org.jfree.chart.renderer.category.AreaRenderer;
import org.jfree.data.category.DefaultCategoryDataset;

import javax.swing.*;
import java.awt.*;
import java.awt.geom.Line2D;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.text.DecimalFormat;
import java.util.Locale;

/**
 * HighRiskPanel
 *
 * - Loads user data (strict: username required).
 * - Layout:
 *   1) Master flowchart (2x4)
 *   2) Investment split grid (2x4) - GOLD / MF / STOCKS primary split + others equally
 *   3) Asset detail grid (2x4)
 *   4) Charts: stacked bar, area, all-in line, summary
 *   5) Info / warnings / advice
 *
 * Behaviour mirrors MediumRiskPanel but for high-risk assets.
 */
public class HighRiskPanel extends JPanel implements RefreshListener {

    private final String username;

    // user fields with defaults
    private String name = "User";
    private int age = 30;
    private String occupation = "Unknown";
    private String jobType = "Unknown";
    private double investAmount = 500_000.0;
    private int duration = 10;
    private String riskLevel = "High";

    // baseline nominal annual rates (will be tuned by riskLevel)
    private double goldRate = 0.06;
    private double silverRate = 0.08;
    private double diamondRate = 0.12;
    private double mfRate = 0.10;
    private double stockRate = 0.20;
    private double crudeRate = 0.14;
    private double mineralsRate = 0.16;
    private double equitiesRate = 0.22;
    private double forexRate = 0.25;
    private double energyRate = 0.15;
    private double landRate = 0.11;

    // Allocation policy: portion to primary three (Gold / MF / Stocks)
    private static final double PRIMARY_SHARE = 0.70;
    private static final double SECONDARY_SHARE = 0.30;

    private final DecimalFormat moneyFmt = new DecimalFormat("₹#,##0");

    public HighRiskPanel(String username) {
        this.username = username;
        // initial load
        loadUserDataForUsername();

        // register for refresh events
        UIUpdateNotifier.getInstance().register(this);

        // build UI (previous constructor UI code should be moved here)
        buildUI();
    }

    private void buildUI() {
        removeAll();
        setLayout(new BorderLayout());
        // overall preferred width larger so horizontal scrolling will appear when needed
        setPreferredSize(new Dimension(1100, 1600));

        JLabel title = new JLabel("", SwingConstants.CENTER);
        title.setFont(new Font("Segoe UI", Font.BOLD, 20));
        add(title, BorderLayout.NORTH);

        if (username == null || username.isBlank()) {
            title.setText("High Risk Investment Overview");
            JPanel msg = new JPanel(new BorderLayout());
            JLabel warning = new JLabel("<html><center><b>No username provided.</b><br>Pass the logged-in username to load personal data.</center></html>", SwingConstants.CENTER);
            warning.setFont(new Font("Segoe UI", Font.PLAIN, 16));
            msg.add(warning, BorderLayout.CENTER);
            msg.setPreferredSize(new Dimension(900, 220));
            add(msg, BorderLayout.CENTER);
            return;
        }

        boolean loaded = loadUserDataForUsername();
        if (!loaded) {
            title.setText("High Risk Investment Overview");
            JPanel msg = new JPanel(new BorderLayout());
            JLabel warning = new JLabel("<html><center><b>User not found: " + username + "</b><br>Please check username or register.</center></html>", SwingConstants.CENTER);
            warning.setFont(new Font("Segoe UI", Font.PLAIN, 16));
            msg.add(warning, BorderLayout.CENTER);
            msg.setPreferredSize(new Dimension(900, 220));
            add(msg, BorderLayout.CENTER);
            return;
        }

        title.setText("High Risk Investment Overview - " + name + " (" + riskLevel + ")");

        // Build main content vertically
        JPanel main = new JPanel();
        main.setLayout(new BoxLayout(main, BoxLayout.Y_AXIS));
        main.setBorder(BorderFactory.createEmptyBorder(12, 12, 12, 12));

        // 1) Master flowchart (2x4)
        main.add(createMasterFlowchartPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

        // separator
        JSeparator sep1 = new JSeparator(SwingConstants.HORIZONTAL);
        sep1.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sep1);
        main.add(Box.createRigidArea(new Dimension(0, 25)));

        // 2) Investment Split grid (2x4)
        main.add(createInvestmentSplitGridPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

        // separator
        JSeparator sep2 = new JSeparator(SwingConstants.HORIZONTAL);
        sep2.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sep2);
        main.add(Box.createRigidArea(new Dimension(0, 25)));

        // 3) Asset detail grid (2x4)
        main.add(createAssetDetailGridPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

        // separator
        JSeparator sep3 = new JSeparator(SwingConstants.HORIZONTAL);
        sep3.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sep3);
        main.add(Box.createRigidArea(new Dimension(0, 25)));

        // 4) Charts
        main.add(createChartsPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

        // 5) Info / warnings / advice
        main.add(createInfoPanel());

        // Make scrollpane with both scrollbars as requested
        JScrollPane sp = new JScrollPane(main,
                JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED,
                JScrollPane.HORIZONTAL_SCROLLBAR_AS_NEEDED);
        sp.getVerticalScrollBar().setUnitIncrement(18);
        sp.getHorizontalScrollBar().setUnitIncrement(18);

        add(sp, BorderLayout.CENTER);
    }

    // ---------------- Database loading ----------------
    private boolean loadUserDataForUsername() {
        String sql = """
                SELECT name, age, occupation, jobType, investAmount, duration, riskLevel
                FROM users
                WHERE username = ?
                LIMIT 1
                """;
        try (Connection con = DatabaseConnection.getConnection();
             PreparedStatement pst = con.prepareStatement(sql)) {

            if (con == null) {
                System.err.println("HighRiskPanel: DB connection null.");
                return false;
            }

            pst.setString(1, username.trim());
            try (ResultSet rs = pst.executeQuery()) {
                if (rs.next()) {
                    String dbName = rs.getString("name");
                    if (dbName != null && !dbName.isBlank()) this.name = dbName;

                    int dbAge = rs.getInt("age");
                    if (!rs.wasNull() && dbAge > 0) this.age = dbAge;

                    String dbOcc = rs.getString("occupation");
                    if (dbOcc != null && !dbOcc.isBlank()) this.occupation = dbOcc;

                    String dbJob = rs.getString("jobType");
                    if (dbJob != null && !dbJob.isBlank()) this.jobType = dbJob;

                    double dbInvest = rs.getDouble("investAmount");
                    if (!rs.wasNull() && dbInvest > 0) this.investAmount = dbInvest;

                    int dbDuration = rs.getInt("duration");
                    if (!rs.wasNull() && dbDuration > 0) this.duration = dbDuration;

                    String dbRisk = rs.getString("riskLevel");
                    if (dbRisk != null && !dbRisk.isBlank()) this.riskLevel = dbRisk;

                    applyRiskLevelToRates();
                    return true;
                } else {
                    return false;
                }
            }

        } catch (SQLException e) {
            e.printStackTrace();
            return false;
        }
    }

    private void applyRiskLevelToRates() {
        String rl = riskLevel == null ? "" : riskLevel.toLowerCase(Locale.ROOT);
        switch (rl) {
            case "very low", "conservative" -> {
                goldRate = 0.05; silverRate = 0.06; diamondRate = 0.08; mfRate = 0.07; stockRate = 0.10;
                crudeRate = 0.08; mineralsRate = 0.07; equitiesRate = 0.10; forexRate = 0.09; energyRate = 0.07; landRate = 0.06;
            }
            case "low" -> {
                goldRate = 0.06; silverRate = 0.07; diamondRate = 0.10; mfRate = 0.09; stockRate = 0.12;
                crudeRate = 0.10; mineralsRate = 0.09; equitiesRate = 0.12; forexRate = 0.11; energyRate = 0.09; landRate = 0.08;
            }
            case "medium" -> {
                goldRate = 0.06; silverRate = 0.08; diamondRate = 0.12; mfRate = 0.10; stockRate = 0.16;
                crudeRate = 0.12; mineralsRate = 0.13; equitiesRate = 0.16; forexRate = 0.18; energyRate = 0.11; landRate = 0.09;
            }
            case "high" -> {
                goldRate = 0.07; silverRate = 0.10; diamondRate = 0.14; mfRate = 0.11; stockRate = 0.20;
                crudeRate = 0.14; mineralsRate = 0.16; equitiesRate = 0.22; forexRate = 0.25; energyRate = 0.15; landRate = 0.11;
            }
            default -> { /* keep defaults */ }
        }
    }

    // ---------------- Master flowchart (2x4) ----------------
    private JPanel createMasterFlowchartPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(1100, 360));
        container.setBorder(BorderFactory.createTitledBorder("Asset Classes (2×4)"));

        JPanel canvas = new JPanel() {
            @Override
            protected void paintComponent(Graphics g) {
                super.paintComponent(g);
                int w = Math.max(1100, getWidth());
                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

                int rootW = 240, rootH = 50;
                int rootX = (w - rootW) / 2;
                int rootY = 10;

                g2.setColor(new Color(200, 50, 50));
                g2.fillRoundRect(rootX, rootY, rootW, rootH, 14, 14);
                g2.setColor(Color.WHITE);
                // show label + invested amount inside root box
                drawMultilineCentered(g2,
                        "INVESTMENT\n" + moneyFmt.format(investAmount),
                        new Rectangle(rootX, rootY, rootW, rootH),
                        new Font("Segoe UI", Font.BOLD, 16)
                );

                String[] assets = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities"};
                int cols = 4;
                int childW = 170, childH = 42;
                int gapX = 25;
                int totalWidth = childW * cols + gapX * (cols - 1);
                int startX = (w - totalWidth) / 2;
                int firstRowY = rootY + rootH + 60;

                for (int i = 0; i < assets.length; i++) {
                    int row = i / cols;
                    int col = i % cols;
                    int cx = startX + col * (childW + gapX);
                    int cy = firstRowY + row * (childH + 55);

                    // connector
                    g2.setColor(Color.DARK_GRAY);
                    g2.draw(new Line2D.Double(rootX + rootW / 2, rootY + rootH, cx + childW / 2, cy));

                    // child box
                    g2.setColor(new Color(60, 60, 60));
                    g2.fillRoundRect(cx, cy, childW, childH, 10, 10);
                    g2.setColor(Color.WHITE);
                    drawCenteredString(g2, assets[i], new Rectangle(cx, cy, childW, childH), new Font("Segoe UI", Font.BOLD, 13));
                }
            }
        };

        canvas.setPreferredSize(new Dimension(1080, 340));
        container.add(canvas, BorderLayout.CENTER);
        return container;
    }

    // ---------------- Investment split (2x4 grid showing amounts) ----------------
    private JPanel createInvestmentSplitGridPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(1100, 240));
        container.setBorder(BorderFactory.createTitledBorder("Investment Split — Amounts per Asset"));

        // display assets in the grid (3 primary + N secondary)
        String[] assets = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities"};

        // primary allocation among Gold / MF / Stocks according to risk-level percentages (sum=1)
        double[] threeAlloc = getAllocationByRisk(); // gold, mf, stocks
        double goldAmt = investAmount * PRIMARY_SHARE * threeAlloc[0];
        double mfAmt = investAmount * PRIMARY_SHARE * threeAlloc[1];
        double stocksAmt = investAmount * PRIMARY_SHARE * threeAlloc[2];

        // compute secondary count based on how many slots are shown (assets.length - 3)
        int secondaryCount = Math.max(0, assets.length - 3);
        double secondaryPerAmt = secondaryCount > 0 ? (SECONDARY_SHARE / (double) secondaryCount) * investAmount : 0.0;

        // build amounts array in same order as assets[]
        double[] amounts = new double[assets.length];
        for (int i = 0; i < assets.length; i++) {
            String a = assets[i];
            switch (a) {
                case "Gold" -> amounts[i] = goldAmt;
                case "Mutual Funds" -> amounts[i] = mfAmt;
                case "Stocks" -> amounts[i] = stocksAmt;
                default -> amounts[i] = secondaryPerAmt;
            }
        }

        JPanel grid = new JPanel(new GridLayout(2, 4, 14, 14));
        grid.setPreferredSize(new Dimension(1080, 200));

        Color[] colors = {
                new Color(212, 175, 55),
                new Color(192, 192, 192),
                new Color(205, 127, 50),
                new Color(76, 175, 80),
                new Color(244, 67, 54),
                new Color(96, 125, 139),
                new Color(139, 69, 19),
                new Color(121,85,72)
        };

        for (int i = 0; i < assets.length; i++) {
            grid.add(makeAmountCard(assets[i], amounts[i], colors[i]));
        }

        container.add(grid, BorderLayout.CENTER);
        return container;
    }

    private JPanel makeAmountCard(String title, double amt, Color color) {
        JPanel card = new JPanel(new BorderLayout());
        card.setBorder(BorderFactory.createLineBorder(Color.LIGHT_GRAY));
        card.setBackground(Color.WHITE);
        card.setPreferredSize(new Dimension(220, 120));

        JPanel top = new JPanel(new GridBagLayout());
        top.setBackground(color);
        JLabel lab = new JLabel(title);
        lab.setForeground(Color.WHITE);
        lab.setFont(new Font("Segoe UI", Font.BOLD, 13));
        top.add(lab);
        top.setPreferredSize(new Dimension(220, 36));
        card.add(top, BorderLayout.NORTH);

        JLabel amtLabel = new JLabel(moneyFmt.format(amt), SwingConstants.CENTER);
        amtLabel.setFont(new Font("Segoe UI", Font.BOLD, 14));
        amtLabel.setBorder(BorderFactory.createEmptyBorder(8, 6, 8, 6));
        card.add(amtLabel, BorderLayout.CENTER);

        JLabel pctLabel = new JLabel("<html><center>" + relativePctStringForDisplay(title) + "</center></html>", SwingConstants.CENTER);
        pctLabel.setFont(new Font("Segoe UI", Font.PLAIN, 11));
        pctLabel.setBorder(BorderFactory.createEmptyBorder(0, 6, 6, 6));
        card.add(pctLabel, BorderLayout.SOUTH);

        return card;
    }

    private String relativePctStringForDisplay(String asset) {
        // compute using same assets definition as createInvestmentSplitGridPanel
        String[] assets = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities"};
        int secondaryCount = Math.max(0, assets.length - 3);

        double[] alloc3 = getAllocationByRisk();
        double goldAmt = investAmount * PRIMARY_SHARE * alloc3[0];
        double mfAmt = investAmount * PRIMARY_SHARE * alloc3[1];
        double stocksAmt = investAmount * PRIMARY_SHARE * alloc3[2];
        double secondaryPer = secondaryCount > 0 ? (SECONDARY_SHARE / (double) secondaryCount) * investAmount : 0.0;

        double val;
        switch (asset) {
            case "Gold": val = goldAmt; break;
            case "Mutual Funds": val = mfAmt; break;
            case "Stocks": val = stocksAmt; break;
            default: val = secondaryPer; break;
        }
        double pct = (val / investAmount) * 100.0;
        return String.format(Locale.ENGLISH, "%.1f%% of total", pct);
    }

    // ---------------- Asset detail grid (2x4) ----------------
    private JPanel createAssetDetailGridPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(1100, 420));
        container.setBorder(BorderFactory.createTitledBorder("Assets — Details (2×4 grid)"));

        JPanel grid = new JPanel(new GridLayout(2, 4, 14, 14));
        grid.setPreferredSize(new Dimension(1080, 360));

        grid.add(makeAssetCard("Gold", "Physical, ETFs, SGBs", "Hedge vs inflation; moderate long-term returns.", new Color(212,175,55)));
        grid.add(makeAssetCard("Silver", "Industrial, Jewellery, ETFs", "More volatile than gold; industrial demand matters.", new Color(192,192,192)));
        grid.add(makeAssetCard("Diamonds", "Jewellery, luxury asset", "Speculative; store of value by rarity.", new Color(205,127,50)));
        grid.add(makeAssetCard("Mutual Funds", "Equity, Debt, Hybrid", "Pooled funds managed by professionals.", new Color(76,175,80)));
        grid.add(makeAssetCard("Stocks", "Large/Mid/Small cap", "Direct equity ownership; high volatility.", new Color(244,67,54)));
        grid.add(makeAssetCard("Crude Oil", "Commodities & energy markets", "Highly cyclical & geopolitically sensitive.", new Color(96,125,139)));
        grid.add(makeAssetCard("Mining/Rare Metals", "Mining & strategic minerals", "High upside in supply constraints; high risk.", new Color(139,69,19)));
        grid.add(makeAssetCard("Direct Equities", "Single company stocks", "Potential high returns; requires research.", new Color(121,85,72)));

        container.add(grid, BorderLayout.CENTER);
        return container;
    }

    private JPanel makeAssetCard(String title, String subtypes, String desc, Color color) {
        JPanel card = new JPanel(new BorderLayout());
        card.setBackground(Color.WHITE);
        card.setBorder(BorderFactory.createLineBorder(Color.LIGHT_GRAY));
        card.setPreferredSize(new Dimension(240, 160));

        JPanel top = new JPanel(new GridBagLayout());
        top.setBackground(color);
        JLabel lab = new JLabel(title);
        lab.setForeground(Color.WHITE);
        lab.setFont(new Font("Segoe UI", Font.BOLD, 13));
        top.add(lab);
        top.setPreferredSize(new Dimension(240, 36));
        card.add(top, BorderLayout.NORTH);

        JLabel st = new JLabel("<html><small>" + subtypes + "</small></html>");
        st.setBorder(BorderFactory.createEmptyBorder(6, 6, 0, 6));
        card.add(st, BorderLayout.NORTH);

        JTextArea ta = new JTextArea(desc);
        ta.setLineWrap(true);
        ta.setWrapStyleWord(true);
        ta.setEditable(false);
        ta.setFont(new Font("Segoe UI", Font.PLAIN, 12));
        ta.setBorder(BorderFactory.createEmptyBorder(6, 6, 6, 6));
        card.add(ta, BorderLayout.CENTER);

        return card;
    }

    // ---------------- Charts (stacked, area, all-in, summary) ----------------
    private JPanel createChartsPanel() {
        JPanel container = new JPanel();
        container.setLayout(new GridLayout(2, 2, 12, 12));
        container.setPreferredSize(new Dimension(1080, 720));

        JFreeChart stacked = createStackedBarChart();
        ChartPanel stackedPanel = new ChartPanel(stacked);
        stackedPanel.setPreferredSize(new Dimension(520, 340));
        stackedPanel.setBorder(BorderFactory.createTitledBorder("Asset Growth Over Years — Stacked Bar"));

        JFreeChart area = createAreaChart();
        ChartPanel areaPanel = new ChartPanel(area);
        areaPanel.setPreferredSize(new Dimension(520, 340));
        areaPanel.setBorder(BorderFactory.createTitledBorder("Cumulative Growth — Area Chart"));

        JFreeChart allIn = createAllInLineChart();
        ChartPanel allInPanel = new ChartPanel(allIn);
        allInPanel.setPreferredSize(new Dimension(520, 340));
        allInPanel.setBorder(BorderFactory.createTitledBorder("All-in Scenarios (Each Asset)"));

        ChartPanel summary = new ChartPanel(createSummaryBarChart());
        summary.setPreferredSize(new Dimension(520, 340));
        summary.setBorder(BorderFactory.createTitledBorder("Projected Value at Year " + duration));

        container.add(stackedPanel);
        container.add(areaPanel);
        container.add(allInPanel);
        container.add(summary);

        return container;
    }

    private JFreeChart createStackedBarChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();

        String[] labels = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities", "FOREX", "Energy Plants", "Land"};
        double[] rates = {goldRate, silverRate, diamondRate, mfRate, stockRate, crudeRate, mineralsRate, equitiesRate, forexRate, energyRate, landRate};

        for (int year = 1; year <= duration; year++) {
            for (int i = 0; i < labels.length; i++) {
                dataset.addValue(investAmount * Math.pow(1 + rates[i], year), labels[i], "Y" + year);
            }
        }

        JFreeChart chart = ChartFactory.createStackedBarChart(
                "High Risk: Asset Growth Over " + duration + " Years",
                "Year",
                "Value (₹)",
                dataset,
                PlotOrientation.VERTICAL,
                true, true, false
        );

        CategoryPlot plot = chart.getCategoryPlot();
        NumberAxis range = (NumberAxis) plot.getRangeAxis();
        range.setAutoRangeIncludesZero(true);
        return chart;
    }

    private JFreeChart createAreaChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();

        double[] accum = new double[11];
        double[] rates = {goldRate, silverRate, diamondRate, mfRate, stockRate, crudeRate, mineralsRate, equitiesRate, forexRate, energyRate, landRate};
        String[] labels = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities", "FOREX", "Energy Plants", "Land"};

        for (int y = 1; y <= duration; y++) {
            for (int i = 0; i < labels.length; i++) {
                accum[i] += investAmount * Math.pow(1 + rates[i], y);
                dataset.addValue(accum[i], labels[i] + " (cumulative)", "Y" + y);
            }
        }

        JFreeChart chart = ChartFactory.createAreaChart(
                "Cumulative Asset Values (Simplified)",
                "Year",
                "Cumulative (₹)",
                dataset,
                PlotOrientation.VERTICAL,
                true, true, false
        );

        CategoryPlot plot = chart.getCategoryPlot();
        AreaRenderer renderer = new AreaRenderer();
        plot.setRenderer(renderer);
        return chart;
    }

    private JFreeChart createAllInLineChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();
        String[] labels = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities", "FOREX", "Energy Plants", "Land"};
        double[] rates = {goldRate, silverRate, diamondRate, mfRate, stockRate, crudeRate, mineralsRate, equitiesRate, forexRate, energyRate, landRate};

        for (int year = 1; year <= duration; year++) {
            for (int i = 0; i < labels.length; i++) {
                dataset.addValue(investAmount * Math.pow(1 + rates[i], year), "All-in " + labels[i], "Y" + year);
            }
        }

        JFreeChart chart = ChartFactory.createLineChart(
                "If you invested ALL in one asset",
                "Year",
                "Value (₹)",
                dataset,
                PlotOrientation.VERTICAL,
                true, true, false
        );

        return chart;
    }

    private JFreeChart createSummaryBarChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();
        String[] labels = {"Gold", "Silver", "Diamonds", "Mutual Funds", "Stocks", "Crude Oil", "Rare Metals", "Direct Equities", "FOREX", "Energy Plants", "Land"};
        double[] rates = {goldRate, silverRate, diamondRate, mfRate, stockRate, crudeRate, mineralsRate, equitiesRate, forexRate, energyRate, landRate};

        for (int i = 0; i < labels.length; i++) {
            dataset.addValue(investAmount * Math.pow(1 + rates[i], duration), labels[i], "Projected");
        }

        JFreeChart chart = ChartFactory.createBarChart(
                "Projected Value at Year " + duration,
                "Asset",
                "Value (₹)",
                dataset,
                PlotOrientation.VERTICAL,
                true, true, false
        );

        return chart;
    }

    // ---------------- Info / Advice ----------------
// ---------------- Info / Advice ----------------
    private JPanel createInfoPanel() {

        JPanel info = new JPanel(new BorderLayout());
        info.setPreferredSize(new Dimension(1080, 520));
        info.setBorder(BorderFactory.createTitledBorder("Detailed Explanation, Warnings & Advice (High Risk)"));

        JTextArea text = new JTextArea();
        text.setEditable(false);
        text.setFont(new Font("Segoe UI", Font.PLAIN, 13));

        StringBuilder sb = new StringBuilder();

        sb.append("Investment Summary for ").append(name).append("\n");
        sb.append("Age: ").append(age)
                .append(" | Occupation: ").append(occupation)
                .append(" | Job Type: ").append(jobType).append("\n\n");

        sb.append("High-Risk Asset Classes (as shown in your flowchart):\n");
        sb.append("• Gold\n");
        sb.append("• Silver\n");
        sb.append("• Diamonds\n");
        sb.append("• Mutual Funds\n");
        sb.append("• Stocks\n");
        sb.append("• Crude Oil\n");
        sb.append("• Rare Metals\n");
        sb.append("• Direct Equities\n\n");

        // ---------------- Asset Explanations ----------------
        sb.append("Asset Explanations:\n");
        sb.append("• Gold: Hedge vs inflation; moderate stability.\n");
        sb.append("• Silver: Higher volatility; driven by industrial demand.\n");
        sb.append("• Diamonds: Rarity-driven luxury; speculative.\n");
        sb.append("• Mutual Funds: Diversified professionally managed funds.\n");
        sb.append("• Stocks: High growth and volatility.\n");
        sb.append("• Crude Oil: Commodity driven by geopolitics.\n");
        sb.append("• Rare Metals: Strategic metals with high upside.\n");
        sb.append("• Direct Equities: Single company exposure; high research need.\n\n");

        // ---------------- Assumed Annual Returns ----------------
        sb.append("Assumed Nominal Annual Returns Used:\n");
        sb.append("• Gold: ").append(pct(goldRate)).append("\n");
        sb.append("• Silver: ").append(pct(silverRate)).append("\n");
        sb.append("• Diamonds: ").append(pct(diamondRate)).append("\n");
        sb.append("• Mutual Funds: ").append(pct(mfRate)).append("\n");
        sb.append("• Stocks: ").append(pct(stockRate)).append("\n");
        sb.append("• Crude Oil: ").append(pct(crudeRate)).append("\n");
        sb.append("• Rare Metals: ").append(pct(mineralsRate)).append("\n");
        sb.append("• Direct Equities: ").append(pct(equitiesRate)).append("\n\n");

        sb.append("Current Investment: ").append(moneyFmt.format(investAmount)).append("\n");
        sb.append("Duration: ").append(duration).append(" years\n\n");

        // ---------------- Recommended Split (ALL 8 ASSETS) ----------------
        double[] alloc3 = getAllocationByRisk();  // {gold, mf, stocks}

        // PRIMARY SHARE — 70% split among Gold / MF / Stocks
        double goldAmt     = investAmount * PRIMARY_SHARE * alloc3[0];
        double mfAmt       = investAmount * PRIMARY_SHARE * alloc3[1];
        double stocksAmt   = investAmount * PRIMARY_SHARE * alloc3[2];

        // SECONDARY SHARE — 30% split equally among Silver, Diamonds, Crude Oil, Rare Metals, Direct Equities
        int secondaryCount = 5;
        double secondaryPer = (SECONDARY_SHARE / secondaryCount) * investAmount;

        double silverAmt      = secondaryPer;
        double diamondAmt     = secondaryPer;
        double crudeAmt       = secondaryPer;
        double rareMetalAmt   = secondaryPer;
        double directEqAmt    = secondaryPer;

        sb.append("Recommended Split (All 8 Assets) based on risk level '")
                .append(riskLevel).append("':\n\n");

        sb.append("PRIMARY SHARE (70% of total):\n");
        sb.append("• Gold: ").append((int)(alloc3[0] * 100)).append("% of PRIMARY → ")
                .append(moneyFmt.format(goldAmt)).append("\n");
        sb.append("• Mutual Funds: ").append((int)(alloc3[1] * 100)).append("% of PRIMARY → ")
                .append(moneyFmt.format(mfAmt)).append("\n");
        sb.append("• Stocks: ").append((int)(alloc3[2] * 100)).append("% of PRIMARY → ")
                .append(moneyFmt.format(stocksAmt)).append("\n\n");

        sb.append("SECONDARY SHARE (30% of total — equally split among 5 assets):\n");
        sb.append("• Silver: ").append(moneyFmt.format(silverAmt)).append("\n");
        sb.append("• Diamonds: ").append(moneyFmt.format(diamondAmt)).append("\n");
        sb.append("• Crude Oil: ").append(moneyFmt.format(crudeAmt)).append("\n");
        sb.append("• Rare Metals: ").append(moneyFmt.format(rareMetalAmt)).append("\n");
        sb.append("• Direct Equities: ").append(moneyFmt.format(directEqAmt)).append("\n\n");

        // ---------------- ALL-IN PROJECTIONS ----------------
        sb.append("What if you invested ALL your money in ONE asset (Projection at year ")
                .append(duration).append("):\n");

        sb.append("• Gold: ").append(moneyFmt.format(investAmount * Math.pow(1 + goldRate, duration))).append("\n");
        sb.append("• Silver: ").append(moneyFmt.format(investAmount * Math.pow(1 + silverRate, duration))).append("\n");
        sb.append("• Diamonds: ").append(moneyFmt.format(investAmount * Math.pow(1 + diamondRate, duration))).append("\n");
        sb.append("• Mutual Funds: ").append(moneyFmt.format(investAmount * Math.pow(1 + mfRate, duration))).append("\n");
        sb.append("• Stocks: ").append(moneyFmt.format(investAmount * Math.pow(1 + stockRate, duration))).append("\n");
        sb.append("• Crude Oil: ").append(moneyFmt.format(investAmount * Math.pow(1 + crudeRate, duration))).append("\n");
        sb.append("• Rare Metals: ").append(moneyFmt.format(investAmount * Math.pow(1 + mineralsRate, duration))).append("\n");
        sb.append("• Direct Equities: ").append(moneyFmt.format(investAmount * Math.pow(1 + equitiesRate, duration))).append("\n\n");

        // ---------------- Warnings ----------------
        sb.append("Warnings & Practical Considerations:\n");
        if (age >= 60) {
            sb.append("• At age ").append(age).append(", reduce exposure to high volatility assets.\n");
        } else if (age <= 30) {
            sb.append("• At age ").append(age).append(", high growth potential but maintain emergency fund.\n");
        } else {
            sb.append("• Balanced allocation recommended.\n");
        }

        if (occupation.toLowerCase().contains("business")) {
            sb.append("• Business income fluctuates — keep 6–12 month liquidity.\n");
        }
        if (jobType.toLowerCase().contains("part") || jobType.toLowerCase().contains("unemployed")) {
            sb.append("• Avoid locking savings in illiquid high-risk assets.\n");
        }

        sb.append("\nAdvice:\n");
        sb.append("• Maintain health insurance.\n");
        sb.append("• Use diversification to reduce risk.\n");
        sb.append("• Rebalance periodically; avoid emotional investing.\n");
        sb.append("• These projections are simplified and do not include taxes, fees, or volatility.\n");

        text.setText(sb.toString());
        text.setCaretPosition(0);

        info.add(new JScrollPane(text,
                        JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED,
                        JScrollPane.HORIZONTAL_SCROLLBAR_AS_NEEDED),
                BorderLayout.CENTER
        );

        return info;
    }


    // ------------- Helpers & utilities -------------
    private double[] getAllocationByRisk() {
        String rl = (riskLevel == null) ? "" : riskLevel.toLowerCase(Locale.ROOT);
        return switch (rl) {
            case "very low", "conservative" -> new double[]{0.4, 0.4, 0.2};
            case "low" -> new double[]{0.3, 0.45, 0.25};
            case "medium" -> new double[]{0.25, 0.40, 0.35};
            case "high" -> new double[]{0.15, 0.35, 0.50};
            default -> new double[]{0.25, 0.40, 0.35};
        };
    }

    private void drawCenteredString(Graphics2D g2, String text, Rectangle rect, Font font) {
        Font old = g2.getFont();
        g2.setFont(font);
        FontMetrics fm = g2.getFontMetrics();
        int x = rect.x + (rect.width - fm.stringWidth(text)) / 2;
        int y = rect.y + ((rect.height - fm.getHeight()) / 2) + fm.getAscent();
        g2.drawString(text, x, y);
        g2.setFont(old);
    }

    // NEW: draw multiline centered helper (used for investment box)
    private void drawMultilineCentered(Graphics2D g2, String text, Rectangle rect, Font font) {
        Font old = g2.getFont();
        g2.setFont(font);
        FontMetrics fm = g2.getFontMetrics();
        String[] lines = text.split("\n");
        int totalH = lines.length * fm.getHeight();
        int startY = rect.y + (rect.height - totalH) / 2 + fm.getAscent();
        for (int i = 0; i < lines.length; i++) {
            String line = lines[i];
            int x = rect.x + (rect.width - fm.stringWidth(line)) / 2;
            int y = startY + i * fm.getHeight();
            g2.drawString(line, x, y);
        }
        g2.setFont(old);
    }

    private String pct(double r) {
        return String.format(Locale.ENGLISH, "%.1f%%", r * 100);
    }

    @Override
    public void refresh(String user) {
        if (user == null || !user.equals(this.username)) return;
        SwingUtilities.invokeLater(() -> {
            loadUserDataForUsername();
            buildUI();
        });
    }
}

