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
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * MediumRiskPanel
 *
 * - Strict: requires username (exact). If username is missing or not found -> shows message.
 * - Layout:
 *   1) Master Flowchart (2x4 grid) - asset classes
 *   2) Investment Split Flowchart (2x4 grid) - shows amounts for all 8 assets
 *      - Implementation detail: PRIMARY_SHARE of total invested to Gold/MF/Stocks according to risk-level percentages.
 *        SECONDARY_SHARE is split equally among the other five.
 *      - PRIMARY_SHARE = 0.7, SECONDARY_SHARE = 0.3 (tweakable)
 *   3) Asset Grid (2x4) with descriptions
 *   4) Charts (stacked, area, all-in, summary)
 *   5) Detailed explanation / warnings
 *
 * Designed to fit ~800px width; vertical scrolling only.
 */
public class MediumRiskPanel extends JPanel implements RefreshListener {

    private final String username;

    // user loaded fields with defaults
    private String name = "User";
    private int age = 30;
    private String occupation = "Unknown";
    private String jobType = "Unknown";
    private double investAmount = 500_000.0;
    private int duration = 10;
    private String riskLevel = "Medium";

    // nominal annual rates
    private double goldRate = 0.06;
    private double silverRate = 0.08;
    private double mfRate = 0.10;
    private double corporateBondRate = 0.07;
    private double sgbRate = 0.055;
    private double stockRate = 0.16;
    private double realEstateRate = 0.09;
    private double landRate = 0.11;

    // IMPORTANT: how much of total goes to the main 3 assets (Gold/MF/Stocks).
    // Remaining will be split equally among the other 5.
    private static final double PRIMARY_SHARE = 0.70;
    private static final double SECONDARY_SHARE = 0.30;

    private final DecimalFormat moneyFmt = new DecimalFormat("₹#,##0");

    public MediumRiskPanel(String username) {
        this.username = username;
        // initial load
        loadUserDataForUsername();

        // register for refresh events
        UIUpdateNotifier.getInstance().register(this);

        // build UI (previous constructor UI code should be moved to buildUI)
        buildUI();
    }

    private void buildUI() {
        removeAll();
        setLayout(new BorderLayout());
        setPreferredSize(new Dimension(780, 1500));

        JLabel title = new JLabel("", SwingConstants.CENTER);
        title.setFont(new Font("Segoe UI", Font.BOLD, 20));
        add(title, BorderLayout.NORTH);

        if (username == null || username.isBlank()) {
            title.setText("Medium Risk Investment Overview");
            JPanel msg = new JPanel(new BorderLayout());
            JLabel warning = new JLabel("<html><center><b>No username provided.</b><br>Pass the logged-in username to load personal data.</center></html>", SwingConstants.CENTER);
            warning.setFont(new Font("Segoe UI", Font.PLAIN, 16));
            msg.add(warning, BorderLayout.CENTER);
            msg.setPreferredSize(new Dimension(760, 220));
            add(msg, BorderLayout.CENTER);
            return;
        }

        boolean loaded = loadUserDataForUsername();
        if (!loaded) {
            title.setText("Medium Risk Investment Overview");
            JPanel msg = new JPanel(new BorderLayout());
            JLabel warning = new JLabel("<html><center><b>User not found: " + username + "</b><br>Please check username or register.</center></html>", SwingConstants.CENTER);
            warning.setFont(new Font("Segoe UI", Font.PLAIN, 16));
            msg.add(warning, BorderLayout.CENTER);
            msg.setPreferredSize(new Dimension(760, 220));
            add(msg, BorderLayout.CENTER);
            return;
        }

        title.setText("Medium Risk Investment Overview - " + name + " (" + riskLevel + ")");

        // main content vertically stacked
        JPanel main = new JPanel();
        main.setLayout(new BoxLayout(main, BoxLayout.Y_AXIS));
        main.setBorder(BorderFactory.createEmptyBorder(15, 15, 15, 15));

// 1) Master flowchart
        main.add(createMasterFlowchartPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// separator
        JSeparator sepA = new JSeparator(SwingConstants.HORIZONTAL);
        sepA.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sepA);
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// 2) Investment split flowchart
        main.add(createInvestmentSplitGridPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// separator
        JSeparator sepB = new JSeparator(SwingConstants.HORIZONTAL);
        sepB.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sepB);
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// 3) Asset grid
        main.add(createAssetGridPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// separator
        JSeparator sepC = new JSeparator(SwingConstants.HORIZONTAL);
        sepC.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sepC);
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// 4) Charts
        main.add(createChartsPanel());
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// separator
        JSeparator sepD = new JSeparator(SwingConstants.HORIZONTAL);
        sepD.setMaximumSize(new Dimension(Integer.MAX_VALUE, 2));
        main.add(sepD);
        main.add(Box.createRigidArea(new Dimension(0, 35)));

// NOTE: Advice & Theory moved inside the Detailed Explanation panel below.
// (previously: main.add(createAdvicePanel()); main.add(Box.createRigidArea(new Dimension(0,20)); )

// 5) Info panel (now contains Advice & Theory content)
        main.add(createInfoPanel());

// scrollbars
        JScrollPane sp = new JScrollPane(
                main,
                JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED,
                JScrollPane.HORIZONTAL_SCROLLBAR_AS_NEEDED
        );
        sp.getVerticalScrollBar().setUnitIncrement(20);
        sp.getHorizontalScrollBar().setUnitIncrement(20);

        add(sp, BorderLayout.CENTER);

        revalidate();
        repaint();
    }

    // ---------------- Database loading (strict) ----------------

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
                System.err.println("MediumRiskPanel: DB connection null.");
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
                goldRate = 0.05; silverRate = 0.06; mfRate = 0.08; corporateBondRate = 0.06; sgbRate = 0.045; stockRate = 0.10; realEstateRate = 0.06; landRate = 0.07;
            }
            case "low" -> {
                goldRate = 0.06; silverRate = 0.07; mfRate = 0.09; corporateBondRate = 0.065; sgbRate = 0.05; stockRate = 0.12; realEstateRate = 0.07; landRate = 0.08;
            }
            case "medium" -> {
                goldRate = 0.06; silverRate = 0.08; mfRate = 0.10; corporateBondRate = 0.07; sgbRate = 0.055; stockRate = 0.16; realEstateRate = 0.09; landRate = 0.11;
            }
            case "high" -> {
                goldRate = 0.07; silverRate = 0.10; mfRate = 0.11; corporateBondRate = 0.075; sgbRate = 0.06; stockRate = 0.18; realEstateRate = 0.10; landRate = 0.13;
            }
            default -> { /* keep defaults */ }
        }
    }

    // ---------------- 1) Master flowchart (2x4 grid of asset names) ----------------

    private JPanel createMasterFlowchartPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(1100, 360));   // bigger width & height
        container.setBorder(BorderFactory.createTitledBorder("Master Flowchart: Investment → Asset Classes (2×4)"));

        JPanel canvas = new JPanel() {
            @Override
            protected void paintComponent(Graphics g) {
                super.paintComponent(g);

                int w = Math.max(1100, getWidth());  // ensure scrollable large width
                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

                // INVESTMENT box (root)
                int rootW = 240, rootH = 55;
                int rootX = (w - rootW) / 2;
                int rootY = 10;

                g2.setColor(new Color(33, 150, 243));
                g2.fillRoundRect(rootX, rootY, rootW, rootH, 14, 14);
                g2.setColor(Color.WHITE);
                // show label + invested amount inside root box
                drawMultilineCentered(g2,
                        "INVESTMENT\n" + moneyFmt.format(investAmount),
                        new Rectangle(rootX, rootY, rootW, rootH),
                        new Font("Segoe UI", Font.BOLD, 16)
                );

                // assets (2x4 grid)
                String[] assets = {
                        "Gold", "Silver", "Mutual Funds", "Corporate Bonds",
                        "SGBs", "Stocks", "Real Estate", "Land"
                };

                int cols = 4;
                int childW = 170, childH = 45;
                int gapX = 25;
                int totalWidth = childW * cols + gapX * (cols - 1);
                int startX = (w - totalWidth) / 2;

                int firstRowY = rootY + rootH + 60; // spacing to prevent overlap

                for (int i = 0; i < assets.length; i++) {
                    int row = i / cols;
                    int col = i % cols;

                    int cx = startX + col * (childW + gapX);
                    int cy = firstRowY + row * (childH + 55);

                    // connector line
                    g2.setColor(Color.DARK_GRAY);
                    g2.draw(new Line2D.Double(
                            rootX + rootW / 2,
                            rootY + rootH,
                            cx + childW / 2,
                            cy
                    ));

                    // asset color
                    Color color = switch (assets[i]) {
                        case "Gold" -> new Color(212, 175, 55);
                        case "Silver" -> new Color(192, 192, 192);
                        case "Mutual Funds" -> new Color(76, 175, 80);
                        case "Corporate Bonds" -> new Color(96, 125, 139);
                        case "SGBs" -> new Color(205, 127, 50);
                        case "Stocks" -> new Color(244, 67, 54);
                        case "Real Estate" -> new Color(121, 85, 72);
                        default -> new Color(139, 69, 19);
                    };

                    // child box
                    g2.setColor(color);
                    g2.fillRoundRect(cx, cy, childW, childH, 10, 10);
                    g2.setColor(Color.WHITE);

                    drawCenteredString(
                            g2,
                            assets[i],
                            new Rectangle(cx, cy, childW, childH),
                            new Font("Segoe UI", Font.BOLD, 13)
                    );
                }
            }
        };

        canvas.setPreferredSize(new Dimension(1080, 340));  // larger draw area
        container.add(canvas, BorderLayout.CENTER);

        return container;
    }


    // ---------------- 2) Investment Split Flowchart (2x4 grid showing amounts) ----------------

    private JPanel createInvestmentSplitGridPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(760, 200));
        container.setBorder(BorderFactory.createTitledBorder("Investment Split (2×4) — Amounts per Asset"));

        // compute allocations
        double[] threeAlloc = getAllocationByRisk(); // gold, mf, stocks (sum=1)
        // primary share goes to the three main assets as per risk allocation
        double goldAmt = investAmount * PRIMARY_SHARE * threeAlloc[0];
        double mfAmt = investAmount * PRIMARY_SHARE * threeAlloc[1];
        double stocksAmt = investAmount * PRIMARY_SHARE * threeAlloc[2];

        // remaining secondary share split equally among 5 assets
        double secondaryPer = (SECONDARY_SHARE / 5.0) * investAmount;
        double silverAmt = secondaryPer;
        double corpBondAmt = secondaryPer;
        double sgbAmt = secondaryPer;
        double reAmt = secondaryPer;
        double landAmt = secondaryPer;

        String[] assets = {"Gold", "Silver", "Mutual Funds", "Corporate Bonds", "SGBs", "Stocks", "Real Estate", "Land"};
        double[] amounts = {goldAmt, silverAmt, mfAmt, corpBondAmt, sgbAmt, stocksAmt, reAmt, landAmt};

        JPanel grid = new JPanel(new GridLayout(2, 4, 10, 10));
        grid.setPreferredSize(new Dimension(740, 160));

        for (int i = 0; i < assets.length; i++) {
            String a = assets[i];
            double amt = amounts[i];
            Color color = switch (a) {
                case "Gold" -> new Color(212, 175, 55);
                case "Silver" -> new Color(192, 192, 192);
                case "Mutual Funds" -> new Color(76, 175, 80);
                case "Corporate Bonds" -> new Color(96, 125, 139);
                case "SGBs" -> new Color(205, 127, 50);
                case "Stocks" -> new Color(244, 67, 54);
                case "Real Estate" -> new Color(121, 85, 72);
                default -> new Color(139, 69, 19);
            };
            grid.add(makeAmountCard(a, amt, color));
        }

        container.add(grid, BorderLayout.CENTER);
        return container;
    }

    private JPanel makeAmountCard(String title, double amt, Color color) {
        JPanel card = new JPanel(new BorderLayout());
        card.setBorder(BorderFactory.createLineBorder(Color.LIGHT_GRAY));
        card.setBackground(Color.WHITE);
        card.setPreferredSize(new Dimension(180, 120));

        JPanel top = new JPanel(new GridBagLayout());
        top.setBackground(color);
        JLabel lab = new JLabel(title);
        lab.setForeground(Color.WHITE);
        lab.setFont(new Font("Segoe UI", Font.BOLD, 13));
        top.add(lab);
        top.setPreferredSize(new Dimension(180, 34));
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

    // helper to show approximate percent contribution of this asset out of total
    private String relativePctStringForDisplay(String asset) {
        double[] alloc3 = getAllocationByRisk();
        double goldAmt = investAmount * PRIMARY_SHARE * alloc3[0];
        double mfAmt = investAmount * PRIMARY_SHARE * alloc3[1];
        double stocksAmt = investAmount * PRIMARY_SHARE * alloc3[2];
        double secondaryPer = (SECONDARY_SHARE / 5.0) * investAmount;

        double val;
        switch (asset) {
            case "Gold": val = goldAmt; break;
            case "Mutual Funds": val = mfAmt; break;
            case "Stocks": val = stocksAmt; break;
            case "Silver": case "Corporate Bonds": case "SGBs": case "Real Estate": case "Land":
                val = secondaryPer; break;
            default: val = 0;
        }
        double pct = (val / investAmount) * 100.0;
        return String.format(Locale.ENGLISH, "%.1f%% of total", pct);
    }

    // ---------------- 3) Asset 2x4 grid with descriptions ----------------

    private JPanel createAssetGridPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(760, 420));
        container.setBorder(BorderFactory.createTitledBorder("Assets — Details (2×4 grid)"));

        JPanel grid = new JPanel(new GridLayout(2, 4, 10, 10));
        grid.setPreferredSize(new Dimension(740, 360));

        grid.add(makeAssetCard("Gold", "Physical, Digital, ETFs, SGB", "Hedge vs inflation; moderate long-term returns.", new Color(212,175,55)));
        grid.add(makeAssetCard("Silver", "Industrial, Jewellery, ETFs", "More volatile than gold; industrial demand matters.", new Color(192,192,192)));
        grid.add(makeAssetCard("Mutual Funds", "Equity, Debt, Hybrid, Index", "Pooled funds managed by professionals.", new Color(76,175,80)));
        grid.add(makeAssetCard("Corporate Bonds", "Short/Long, IG/HY", "Fixed-income from companies; credit risk.", new Color(96,125,139)));
        grid.add(makeAssetCard("SGBs", "Govt-backed gold bonds", "Interest + gold exposure; sovereign guarantee.", new Color(205,127,50)));
        grid.add(makeAssetCard("Stocks", "Large/Mid/Small cap, ETFs", "High growth potential, high volatility.", new Color(244,67,54)));
        grid.add(makeAssetCard("Real Estate", "Residential, Commercial, REITs", "Illiquid; rental income + appreciation.", new Color(121,85,72)));
        grid.add(makeAssetCard("Land", "Plots, Agricultural", "Speculative, long-term appreciation.", new Color(139,69,19)));

        container.add(grid, BorderLayout.CENTER);
        return container;
    }

    private JPanel makeAssetCard(String title, String subtypes, String desc, Color color) {
        JPanel card = new JPanel(new BorderLayout());
        card.setBackground(Color.WHITE);
        card.setBorder(BorderFactory.createLineBorder(Color.LIGHT_GRAY));
        card.setPreferredSize(new Dimension(180, 160));

        JPanel top = new JPanel(new GridBagLayout());
        top.setBackground(color);
        JLabel lab = new JLabel(title);
        lab.setForeground(Color.WHITE);
        lab.setFont(new Font("Segoe UI", Font.BOLD, 13));
        top.add(lab);
        top.setPreferredSize(new Dimension(180, 36));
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

    // ---------------- 4) Charts (stacked, area, all-in, summary) ----------------

    private JPanel createChartsPanel() {
        JPanel container = new JPanel();
        container.setLayout(new GridLayout(2, 2, 12, 12));
        container.setPreferredSize(new Dimension(760, 720));

        JFreeChart stacked = createStackedBarChart();
        ChartPanel stackedPanel = new ChartPanel(stacked);
        stackedPanel.setPreferredSize(new Dimension(360, 320));
        stackedPanel.setBorder(BorderFactory.createTitledBorder("Asset Growth Over Years — Stacked Bar"));

        JFreeChart area = createAreaChart();
        ChartPanel areaPanel = new ChartPanel(area);
        areaPanel.setPreferredSize(new Dimension(360, 320));
        areaPanel.setBorder(BorderFactory.createTitledBorder("Cumulative Growth — Area Chart"));

        JFreeChart allIn = createAllInLineChart();
        ChartPanel allInPanel = new ChartPanel(allIn);
        allInPanel.setPreferredSize(new Dimension(360, 320));
        allInPanel.setBorder(BorderFactory.createTitledBorder("All-in Scenarios (Each Asset)"));

        ChartPanel summary = new ChartPanel(createSummaryBarChart());
        summary.setPreferredSize(new Dimension(360, 320));
        summary.setBorder(BorderFactory.createTitledBorder("Projected Value at Year " + duration));

        container.add(stackedPanel);
        container.add(areaPanel);
        container.add(allInPanel);
        container.add(summary);

        return container;
    }

    private JFreeChart createStackedBarChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();

        for (int year = 1; year <= duration; year++) {
            dataset.addValue(investAmount * Math.pow(1 + goldRate, year), "Gold", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + silverRate, year), "Silver", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + mfRate, year), "Mutual Funds", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + corporateBondRate, year), "Corporate Bonds", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + sgbRate, year), "SGBs", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + stockRate, year), "Stocks", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + realEstateRate, year), "Real Estate", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + landRate, year), "Land", "Y" + year);
        }

        JFreeChart chart = ChartFactory.createStackedBarChart(
                "Medium Risk: Asset Growth Over " + duration + " Years",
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

        double goldAccum = 0, silverAccum = 0, mfAccum = 0, bondAccum = 0, sgbAccum = 0, stockAccum = 0, reAccum = 0, landAccum = 0;
        for (int year = 1; year <= duration; year++) {
            goldAccum += investAmount * Math.pow(1 + goldRate, year);
            silverAccum += investAmount * Math.pow(1 + silverRate, year);
            mfAccum += investAmount * Math.pow(1 + mfRate, year);
            bondAccum += investAmount * Math.pow(1 + corporateBondRate, year);
            sgbAccum += investAmount * Math.pow(1 + sgbRate, year);
            stockAccum += investAmount * Math.pow(1 + stockRate, year);
            reAccum += investAmount * Math.pow(1 + realEstateRate, year);
            landAccum += investAmount * Math.pow(1 + landRate, year);

            String cat = "Y" + year;
            dataset.addValue(goldAccum, "Gold (cumulative)", cat);
            dataset.addValue(silverAccum, "Silver (cumulative)", cat);
            dataset.addValue(mfAccum, "Mutual Funds (cumulative)", cat);
            dataset.addValue(bondAccum, "Corporate Bonds (cumulative)", cat);
            dataset.addValue(sgbAccum, "SGBs (cumulative)", cat);
            dataset.addValue(stockAccum, "Stocks (cumulative)", cat);
            dataset.addValue(reAccum, "Real Estate (cumulative)", cat);
            dataset.addValue(landAccum, "Land (cumulative)", cat);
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

        for (int year = 1; year <= duration; year++) {
            dataset.addValue(investAmount * Math.pow(1 + goldRate, year), "All-in Gold", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + silverRate, year), "All-in Silver", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + mfRate, year), "All-in Mutual Funds", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + corporateBondRate, year), "All-in Corporate Bonds", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + sgbRate, year), "All-in SGBs", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + stockRate, year), "All-in Stocks", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + realEstateRate, year), "All-in Real Estate", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + landRate, year), "All-in Land", "Y" + year);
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

        dataset.addValue(investAmount * Math.pow(1 + goldRate, duration), "Gold", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + silverRate, duration), "Silver", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + mfRate, duration), "Mutual Funds", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + corporateBondRate, duration), "Corporate Bonds", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + sgbRate, duration), "SGBs", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + stockRate, duration), "Stocks", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + realEstateRate, duration), "Real Estate", "Projected");
        dataset.addValue(investAmount * Math.pow(1 + landRate, duration), "Land", "Projected");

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

    // ---------------- 5) Info / detailed explanation ----------------

    private JPanel createInfoPanel() {
        JPanel info = new JPanel(new BorderLayout());
        info.setPreferredSize(new Dimension(760, 720)); // increased height to hold merged advice
        info.setBorder(BorderFactory.createTitledBorder("Detailed Explanation, Warnings & Advice"));

        JTextArea text = new JTextArea();
        text.setEditable(false);
        text.setFont(new Font("Segoe UI", Font.PLAIN, 13));


        StringBuilder sb = new StringBuilder();
        sb.append("Investment Summary for ").append(name).append("\n");
        sb.append("Age: ").append(age).append(" | Occupation: ").append(occupation).append(" | JobType: ").append(jobType).append("\n\n");
        // --- Merged Advice & Theory content (previously in createAdvicePanel) ---
        sb.append("Assumed annual nominal returns (approx):\n");
        Map<String, Double> assumed = new LinkedHashMap<>();
        assumed.put("Gold", goldRate);
        assumed.put("Silver", silverRate);
        assumed.put("Mutual Funds", mfRate);
        assumed.put("Corporate Bonds", corporateBondRate);
        assumed.put("SGBs", sgbRate);
        assumed.put("Stocks", stockRate);
        assumed.put("Real Estate", realEstateRate);
        assumed.put("Land", landRate);
        for (Map.Entry<String, Double> e : assumed.entrySet()) {
            sb.append(String.format("• %s: %.1f%%\n", e.getKey(), e.getValue() * 100.0));
        }
        sb.append("\n");

        sb.append("Current Investment: ").append(moneyFmt.format(investAmount)).append("\n");
        sb.append("Duration: ").append(duration).append(" years\n\n");

        sb.append("Recommended split based on risk ('").append(riskLevel).append("'):\n");
        double[] alloc3 = getAllocationByRisk(); // gold, mf, stocks
        double goldAmt = investAmount * PRIMARY_SHARE * alloc3[0];
        double mfAmt = investAmount * PRIMARY_SHARE * alloc3[1];
        double stocksAmt = investAmount * PRIMARY_SHARE * alloc3[2];
        double secondaryPer = (SECONDARY_SHARE / 5.0) * investAmount;
        sb.append(String.format("• Gold: %d%% of PRIMARY → %s\n", (int)Math.round(alloc3[0]*100), moneyFmt.format(goldAmt)));
        sb.append(String.format("• Mutual Funds: %d%% of PRIMARY → %s\n", (int)Math.round(alloc3[1]*100), moneyFmt.format(mfAmt)));
        sb.append(String.format("• Stocks: %d%% of PRIMARY → %s\n\n", (int)Math.round(alloc3[2]*100), moneyFmt.format(stocksAmt)));
        sb.append("Secondary assets (split equally):\n");
        sb.append(String.format("• Silver: %s\n", moneyFmt.format(secondaryPer)));
        sb.append(String.format("• Corporate Bonds: %s\n", moneyFmt.format(secondaryPer)));
        sb.append(String.format("• SGBs: %s\n", moneyFmt.format(secondaryPer)));
        sb.append(String.format("• Real Estate: %s\n", moneyFmt.format(secondaryPer)));
        sb.append(String.format("• Land: %s\n", moneyFmt.format(secondaryPer)));
        sb.append("\n");

        sb.append("What happens if you invest ALL the amount in one asset:\n");
        for (Map.Entry<String, Double> e : assumed.entrySet()) {
            String asset = e.getKey();
            double rate = e.getValue();
            double annualNominal = investAmount * rate;
            double projected = investAmount * Math.pow(1 + rate, duration);
            sb.append(String.format("• %s: Invest %s → Annual nominal ≈ %s ; Projected after %d yrs ≈ %s\n",
                    asset,
                    moneyFmt.format(investAmount),
                    moneyFmt.format(annualNominal),
                    duration,
                    moneyFmt.format(projected))
            );
        }
        sb.append("How we split your investment (applied rules):\n");
        sb.append("• PRIMARY_SHARE = ").append((int)(PRIMARY_SHARE*100)).append("% of total invested is allocated to the three main assets: Gold, Mutual Funds, Stocks.\n");
        sb.append("• Those three are split according to your riskLevel (dynamic percentages): ").append(riskLevel).append(".\n");
        sb.append("• SECONDARY_SHARE = ").append((int)(SECONDARY_SHARE*100)).append("% of total invested is split equally among the remaining five assets: Silver, Corporate Bonds, SGBs, Real Estate, Land.\n\n");

        sb.append("Breakdown of main three (by risk level):\n");
        double[] alloc = getAllocationByRisk();
        sb.append(String.format("• Gold: %.0f%% of PRIMARY_SHARE → overall %.1f%% of total\n", alloc[0]*100, alloc[0]*100*PRIMARY_SHARE));
        sb.append(String.format("• Mutual Funds: %.0f%% of PRIMARY_SHARE → overall %.1f%% of total\n", alloc[1]*100, alloc[1]*100*PRIMARY_SHARE));
        sb.append(String.format("• Stocks: %.0f%% of PRIMARY_SHARE → overall %.1f%% of total\n\n", alloc[2]*100, alloc[2]*100*PRIMARY_SHARE));

        sb.append("About each asset (detailed):\n");
        sb.append("• Gold: Physical, ETFs, SGBs. Historically used as an inflation hedge and store of value. Moderate liquidity depending on instrument.\n\n");
        sb.append("• Silver: Industrial use + store of value. More volatile than gold — price influenced heavily by industrial demand.\n\n");
        sb.append("• Mutual Funds: Pooled funds managed by professionals. Equity MFs give growth; debt MFs provide stability.\n\n");
        sb.append("• Corporate Bonds: Company debt; typically higher yield than government bonds, but carry credit risk.\n\n");
        sb.append("• SGBs: Sovereign Gold Bonds issued by government — interest paid periodically and redemption in cash tied to gold price.\n\n");
        sb.append("• Stocks: Direct equity. High growth potential with volatility. Use long-term horizon and diversification.\n\n");
        sb.append("• Real Estate: Rental income + appreciation; illiquid and requires significant investment and maintenance.\n\n");
        sb.append("• Land: Speculative, often long-term, low liquidity and can be high return in select markets.\n\n");

        sb.append("Warnings & suggestions:\n");
        if (age >= 60) {
            sb.append("• At age ").append(age).append(": prioritize liquidity and lower volatility instruments; keep emergency fund.\n");
        } else if (age <= 30) {
            sb.append("• At age ").append(age).append(": you have a longer horizon — you may increase growth assets but keep emergency savings.\n");
        } else {
            sb.append("• Balanced approach recommended; consider SIPs into equity mutual funds to smooth volatility.\n");
        }
        sb.append("\nInsurance: health cover recommended; term insurance if you have dependents.\n");
        sb.append("\nNote: Projections shown are simplified nominal compounding (no fees, taxes or volatility). Use this as a planning tool, not a guarantee.\n\n");



        text.setText(sb.toString());
        text.setCaretPosition(0);

        info.add(new JScrollPane(text,
                JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED,
                JScrollPane.HORIZONTAL_SCROLLBAR_NEVER), BorderLayout.CENTER);

        return info;
    }

    // ---------- Utilities ----------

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

    private String pct(double r) {
        return String.format(Locale.ENGLISH, "%.1f%%", r * 100);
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

    @Override
    public void refresh(String user) {
        if (user == null || !user.equals(this.username)) return;
        SwingUtilities.invokeLater(() -> {
            loadUserDataForUsername();
            buildUI();
        });
    }
}

