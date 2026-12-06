package ui;

import db.DatabaseConnection;
import org.jfree.chart.ChartFactory;
import org.jfree.chart.ChartPanel;
import org.jfree.chart.JFreeChart;
import org.jfree.chart.plot.CategoryPlot;
import org.jfree.chart.plot.PlotOrientation;
import org.jfree.chart.renderer.category.AreaRenderer;
import org.jfree.data.category.DefaultCategoryDataset;
import org.jfree.chart.axis.NumberAxis;

import javax.swing.*;
import java.awt.*;
import java.awt.geom.Line2D;
import java.sql.*;
import java.text.DecimalFormat;
import java.util.Locale;

/**
 * LowRiskPanel
 *
 * - Strict Mode: requires a non-null, non-blank username. If username is missing, no user data is loaded
 *   and a warning message is shown.
 * - Loads only the exact user by username; will NOT fallback to "latest user".
 * - Displays a flowchart split, stacked bar chart, area chart, all-in scenarios chart, and advice/warnings.
 */
public class LowRiskPanel extends JPanel implements RefreshListener {

    private final String username;

    // user loaded fields with safe defaults
    private String name = "User";
    private int age = 30;
    private String occupation = "Unknown";
    private String jobType = "Unknown";
    private double investAmount = 500000; // ₹ default
    private int duration = 10; // years
    private String riskLevel = "Low";

    // assumed annual rates (can be adjusted)
    private double goldRate = 0.06;
    private double mfRate = 0.10;
    private double stockRate = 0.14;

    private final DecimalFormat moneyFmt = new DecimalFormat("₹#,##0");

    public LowRiskPanel(String username) {
        this.username = username;

        // initial load
        // If strict mode and username missing -> show message and return (no DB access)
        if (username == null || username.isBlank()) {
            JLabel title = new JLabel("Low Risk Investment Overview", SwingConstants.CENTER);
            title.setFont(new Font("Segoe UI", Font.BOLD, 20));
            add(title, BorderLayout.NORTH);

            JPanel msg = new JPanel(new BorderLayout());
            JLabel warning = new JLabel("<html><center><b>No username provided.</b><br>LowRiskPanel is in strict mode — please pass the logged-in username to load personal data.</center></html>", SwingConstants.CENTER);
            warning.setFont(new Font("Segoe UI", Font.PLAIN, 16));
            msg.add(warning, BorderLayout.CENTER);
            msg.setPreferredSize(new Dimension(800, 300));
            add(msg, BorderLayout.CENTER);
            return;
        }

        // Attempt to load data for the exact username
        boolean loaded = loadUserDataForUsername();
        if (!loaded) {
            JLabel title = new JLabel("Low Risk Investment Overview", SwingConstants.CENTER);
            title.setFont(new Font("Segoe UI", Font.BOLD, 20));
            add(title, BorderLayout.NORTH);

            JPanel msg = new JPanel(new BorderLayout());
            JLabel warning = new JLabel("<html><center><b>User not found: " + username + "</b><br>Please check the username or register first.</center></html>", SwingConstants.CENTER);
            warning.setFont(new Font("Segoe UI", Font.PLAIN, 16));
            msg.add(warning, BorderLayout.CENTER);
            msg.setPreferredSize(new Dimension(800, 300));
            add(msg, BorderLayout.CENTER);
            return;
        }

        // register for refresh events
        UIUpdateNotifier.getInstance().register(this);

        // build UI (move the big constructor UI block into buildUI())
        buildUI();
    }

    // move the UI-building code into this method (copy the code previously in the constructor)
    private void buildUI() {
        removeAll();
        setLayout(new BorderLayout());
        setPreferredSize(new Dimension(1200, 1000));

        // Title area
        JLabel title = new JLabel("", SwingConstants.CENTER);
        title.setFont(new Font("Segoe UI", Font.BOLD, 20));
        add(title, BorderLayout.NORTH);

        title.setText("Low Risk Investment Overview - " + name + " (" + riskLevel + ")");

        // Main content (scrollable, supports horizontal + vertical scroll)
        JPanel main = new JPanel();
        main.setLayout(new BoxLayout(main, BoxLayout.Y_AXIS));
        main.setBorder(BorderFactory.createEmptyBorder(12, 12, 12, 12));

        main.add(createFlowchartPanel());
        main.add(Box.createRigidArea(new Dimension(0, 12)));
        main.add(createChartsPanel());
        main.add(Box.createRigidArea(new Dimension(0, 12)));
        main.add(createInfoPanel());

        JScrollPane sp = new JScrollPane(main,
                JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED,
                JScrollPane.HORIZONTAL_SCROLLBAR_AS_NEEDED);
        sp.getVerticalScrollBar().setUnitIncrement(16);
        sp.getHorizontalScrollBar().setUnitIncrement(16);

        add(sp, BorderLayout.CENTER);

        revalidate();
        repaint();
    }

    @Override
    public void refresh(String user) {
        if (user == null || !user.equals(this.username)) return;
        // Reload data and rebuild UI
        SwingUtilities.invokeLater(() -> {
            loadUserDataForUsername();
            buildUI();
        });
    }

    /**
     * Loads user data for the exact username.
     * Strict mode: will not fallback to latest user.
     *
     * @return true if the user was found and loaded, false otherwise
     */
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
                System.err.println("LowRiskPanel: Database connection returned null.");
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
                    // user not found
                    return false;
                }
            }
        } catch (SQLException e) {
            e.printStackTrace();
            return false;
        }
    }

    /**
     * Tweak nominal annual rates based on risk level label.
     */
    private void applyRiskLevelToRates() {
        String rl = riskLevel == null ? "" : riskLevel.toLowerCase(Locale.ROOT);
        switch (rl) {
            case "very low", "conservative" -> {
                goldRate = 0.05;
                mfRate = 0.08;
                stockRate = 0.10;
            }
            case "low" -> {
                goldRate = 0.06;
                mfRate = 0.10;
                stockRate = 0.14;
            }
            case "medium" -> {
                goldRate = 0.07;
                mfRate = 0.11;
                stockRate = 0.16;
            }
            case "high" -> {
                goldRate = 0.08;
                mfRate = 0.12;
                stockRate = 0.18;
            }
            default -> {
                // keep defaults
            }
        }
    }

    // ---------------- UI pieces ----------------

    /**
     * Creates a simple flowchart-like panel to visualize allocation split.
     */
    private JPanel createFlowchartPanel() {
        JPanel container = new JPanel(new BorderLayout());
        container.setPreferredSize(new Dimension(1100, 180));
        container.setBorder(BorderFactory.createTitledBorder("Investment Split Flowchart"));

        JPanel canvas = new JPanel() {
            @Override
            protected void paintComponent(Graphics g) {
                super.paintComponent(g);
                int w = getWidth();
                int h = getHeight();
                Graphics2D g2 = (Graphics2D) g;
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);

                int rootW = 260, rootH = 46;
                int rootX = (w - rootW) / 2;
                int rootY = 10;
                g2.setColor(new Color(33, 150, 243));
                g2.fillRoundRect(rootX, rootY, rootW, rootH, 12, 12);
                g2.setColor(Color.WHITE);
                drawCenteredString(g2, "Total Invest: " + moneyFmt.format(investAmount), new Rectangle(rootX, rootY, rootW, rootH), new Font("Segoe UI", Font.BOLD, 14));

                int gapX = 36;
                int childW = 220, childH = 60;
                int yChild = rootY + 90;
                int totalWidth = childW * 3 + gapX * 2;
                int startX = (w - totalWidth) / 2;

                double[] allocPerc = getAllocationByRisk();
                String[] labels = new String[]{"Gold", "Mutual Funds", "Stocks"};
                Color[] colors = new Color[]{new Color(212, 175, 55), new Color(76, 175, 80), new Color(244, 67, 54)};

                for (int i = 0; i < 3; i++) {
                    int cx = startX + i * (childW + gapX);
                    g2.setColor(Color.DARK_GRAY);
                    int x1 = rootX + rootW / 2;
                    int y1 = rootY + rootH;
                    int x2 = cx + childW / 2;
                    int y2 = yChild;
                    g2.draw(new Line2D.Double(x1, y1, x2, y2));

                    g2.setColor(colors[i]);
                    g2.fillRoundRect(cx, yChild, childW, childH, 10, 10);
                    g2.setColor(Color.WHITE);
                    String text = labels[i] + " (" + (int) Math.round(allocPerc[i] * 100) + "%)\n" + moneyFmt.format(investAmount * allocPerc[i]);
                    drawMultilineCentered(g2, text, new Rectangle(cx, yChild, childW, childH), new Font("Segoe UI", Font.BOLD, 12));
                }
            }
        };

        canvas.setPreferredSize(new Dimension(1080, 160));
        container.add(canvas, BorderLayout.CENTER);
        return container;
    }

    /**
     * Returns allocation percentages by risk level (sum to 1.0).
     */
    private double[] getAllocationByRisk() {
        String rl = (riskLevel == null) ? "" : riskLevel.toLowerCase(Locale.ROOT);
        return switch (rl) {
            case "very low", "conservative" -> new double[]{0.6, 0.30, 0.10};
            case "low" -> new double[]{0.50, 0.35, 0.15};
            case "medium" -> new double[]{0.30, 0.40, 0.30};
            case "high" -> new double[]{0.10, 0.40, 0.50};
            default -> new double[]{0.50, 0.35, 0.15};
        };
    }

    /**
     * Create charts area: stacked bar, area chart, all-in scenarios, summary bar.
     */
    private JPanel createChartsPanel() {
        JPanel container = new JPanel();
        container.setLayout(new GridLayout(2, 2, 12, 12));
        container.setPreferredSize(new Dimension(1100, 700));

        JFreeChart stacked = createStackedBarChart();
        ChartPanel stackedPanel = new ChartPanel(stacked);
        stackedPanel.setPreferredSize(new Dimension(520, 320));
        stackedPanel.setBorder(BorderFactory.createTitledBorder("Split over years — Stacked Bar"));

        JFreeChart area = createAreaChart();
        ChartPanel areaPanel = new ChartPanel(area);
        areaPanel.setPreferredSize(new Dimension(520, 320));
        areaPanel.setBorder(BorderFactory.createTitledBorder("Cumulative Growth — Area Chart"));

        JFreeChart allIn = createAllInLineChart();
        ChartPanel allInPanel = new ChartPanel(allIn);
        allInPanel.setPreferredSize(new Dimension(520, 320));
        allInPanel.setBorder(BorderFactory.createTitledBorder("All-in Scenarios (Gold / MF / Stocks)"));

        ChartPanel smallSummary = new ChartPanel(createSummaryBarChart());
        smallSummary.setPreferredSize(new Dimension(520, 320));
        smallSummary.setBorder(BorderFactory.createTitledBorder("Projected Value at Year " + duration));

        container.add(stackedPanel);
        container.add(areaPanel);
        container.add(allInPanel);
        container.add(smallSummary);

        return container;
    }

    private JFreeChart createStackedBarChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();
        double[] alloc = getAllocationByRisk();

        for (int year = 1; year <= duration; year++) {
            double goldVal = investAmount * alloc[0] * Math.pow(1 + goldRate, year);
            double mfVal = investAmount * alloc[1] * Math.pow(1 + mfRate, year);
            double stockVal = investAmount * alloc[2] * Math.pow(1 + stockRate, year);

            String cat = "Y" + year;
            dataset.addValue(goldVal, "Gold", cat);
            dataset.addValue(mfVal, "Mutual Funds", cat);
            dataset.addValue(stockVal, "Stocks", cat);
        }

        JFreeChart chart = ChartFactory.createStackedBarChart(
                "Investment Split Growth Over " + duration + " Years",
                "Year",
                "Value (₹)",
                dataset,
                PlotOrientation.VERTICAL,
                true, true, false
        );

        CategoryPlot plot = chart.getCategoryPlot();
        NumberAxis rangeAxis = (NumberAxis) plot.getRangeAxis();
        rangeAxis.setAutoRangeIncludesZero(true);
        return chart;
    }

    private JFreeChart createAreaChart() {
        DefaultCategoryDataset dataset = new DefaultCategoryDataset();

        double goldAccum = 0, mfAccum = 0, stockAccum = 0;
        for (int year = 1; year <= duration; year++) {
            goldAccum += investAmount * Math.pow(1 + goldRate, year);
            mfAccum += investAmount * Math.pow(1 + mfRate, year);
            stockAccum += investAmount * Math.pow(1 + stockRate, year);
            String cat = "Y" + year;
            dataset.addValue(goldAccum, "Gold (cumulative)", cat);
            dataset.addValue(mfAccum, "Mutual Funds (cumulative)", cat);
            dataset.addValue(stockAccum, "Stocks (cumulative)", cat);
        }

        JFreeChart chart = ChartFactory.createAreaChart(
                "Cumulative Values (simple view)",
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
            dataset.addValue(investAmount * Math.pow(1 + mfRate, year), "All-in Mutual Funds", "Y" + year);
            dataset.addValue(investAmount * Math.pow(1 + stockRate, year), "All-in Stocks", "Y" + year);
        }

        JFreeChart chart = ChartFactory.createLineChart(
                "If you invested ALL amount in one asset",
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
        double[] alloc = getAllocationByRisk();

        double goldFinal = investAmount * alloc[0] * Math.pow(1 + goldRate, duration);
        double mfFinal = investAmount * alloc[1] * Math.pow(1 + mfRate, duration);
        double stockFinal = investAmount * alloc[2] * Math.pow(1 + stockRate, duration);

        dataset.addValue(goldFinal, "Gold", "Projected");
        dataset.addValue(mfFinal, "Mutual Funds", "Projected");
        dataset.addValue(stockFinal, "Stocks", "Projected");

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

    /**
     * Info panel with theory, warnings, and advice.
     */
    private JPanel createInfoPanel() {
        JPanel info = new JPanel();
        info.setLayout(new BorderLayout());
        info.setPreferredSize(new Dimension(1080, 340));
        info.setBorder(BorderFactory.createTitledBorder("Advice, Warnings & Theory"));

        JTextArea text = new JTextArea();
        text.setEditable(false);
        text.setFont(new Font("Segoe UI", Font.PLAIN, 13));

        StringBuilder sb = new StringBuilder();
        sb.append("Investment Summary for ").append(name).append("\n");
        sb.append("Age: ").append(age).append(" | Occupation: ").append(occupation).append(" | JobType: ").append(jobType).append("\n\n");

        sb.append("Assumed annual nominal returns (approx):\n");
        sb.append("• Gold: ").append(pct(goldRate)).append("\n");
        sb.append("• Mutual Funds (avg): ").append(pct(mfRate)).append("\n");
        sb.append("• Stocks (blue chips / diversified): ").append(pct(stockRate)).append("\n\n");

        sb.append("Current Investment: ").append(moneyFmt.format(investAmount)).append("\n");
        sb.append("Duration: ").append(duration).append(" years\n\n");

        double[] alloc = getAllocationByRisk();
        sb.append("Recommended split based on risk ('").append(riskLevel).append("'):\n");
        sb.append("• Gold: ").append((int) Math.round(alloc[0] * 100)).append("%  => ").append(moneyFmt.format(investAmount * alloc[0])).append("\n");
        sb.append("• Mutual Funds: ").append((int) Math.round(alloc[1] * 100)).append("%  => ").append(moneyFmt.format(investAmount * alloc[1])).append("\n");
        sb.append("• Stocks: ").append((int) Math.round(alloc[2] * 100)).append("%  => ").append(moneyFmt.format(investAmount * alloc[2])).append("\n\n");

        sb.append("What happens if you invest ALL the amount in one asset (projected at year ").append(duration).append("):\n");
        sb.append("• All-in Gold: ").append(moneyFmt.format(investAmount * Math.pow(1 + goldRate, duration))).append("\n");
        sb.append("• All-in Mutual Funds: ").append(moneyFmt.format(investAmount * Math.pow(1 + mfRate, duration))).append("\n");
        sb.append("• All-in Stocks: ").append(moneyFmt.format(investAmount * Math.pow(1 + stockRate, duration))).append("\n\n");

        sb.append("Warnings & Considerations:\n");
        if (age >= 60) {
            sb.append("• Age ").append(age).append(": Consider liquidity and lower volatility instruments; prioritize emergency fund and guaranteed income.\n");
        } else if (age <= 25) {
            sb.append("• Age ").append(age).append(": Long investment horizon — you can consider slightly higher equity exposure if comfortable.\n");
        } else {
            sb.append("• Age ").append(age).append(": Balance between growth and safety is sensible.\n");
        }

        String occLower = occupation == null ? "" : occupation.toLowerCase(Locale.ROOT);
        if (occLower.contains("business") || jobType.toLowerCase(Locale.ROOT).contains("self")) {
            sb.append("• Self-employed / business: Income may be variable — keep a larger emergency fund (6-12 months) before locking everything into long-term investments.\n");
        }
        if (jobType.toLowerCase(Locale.ROOT).contains("part") || jobType.toLowerCase(Locale.ROOT).contains("unemployed")) {
            sb.append("• Part-time / Unemployed: Avoid tying up all liquid savings; keep 6+ months expenses in liquid instruments.\n");
        }

        sb.append("\nInsurance & Safety Advice:\n");
        sb.append("• Maintain an emergency fund (3-12 months depending on income stability).\n");
        sb.append("• Health insurance: essential — large medical costs can wipe out investment gains.\n");
        sb.append("• Term life insurance if you have dependents.\n");
        sb.append("• Consider retirement-specific vehicles for tax efficiency and long-term growth.\n\n");

        sb.append("Theory & Notes:\n");
        sb.append("• Diversification reduces unsystematic risk — splitting among gold, mutual funds and stocks smooths returns.\n");
        sb.append("• Past returns are not guarantees of future performance.\n");
        sb.append("• The charts above show nominal compounding with fixed annual rates (a simplified projection). Real markets vary and include volatility, fees, and taxes.\n\n");

        sb.append("Quick actions:\n");
        sb.append("• Revisit allocation yearly and rebalance.\n");
        sb.append("• Increase equity allocation if your horizon lengthens or your risk tolerance increases.\n");

        text.setText(sb.toString());
        text.setCaretPosition(0);

        info.add(new JScrollPane(text,
                JScrollPane.VERTICAL_SCROLLBAR_AS_NEEDED,
                JScrollPane.HORIZONTAL_SCROLLBAR_AS_NEEDED), BorderLayout.CENTER);

        return info;
    }

    // ---------- Drawing helpers ----------
    private void drawCenteredString(Graphics2D g2, String text, Rectangle rect, Font font) {
        Font old = g2.getFont();
        g2.setFont(font);
        FontMetrics fm = g2.getFontMetrics();
        int x = rect.x + (rect.width - fm.stringWidth(text)) / 2;
        int y = rect.y + ((rect.height - fm.getHeight()) / 2) + fm.getAscent();
        g2.drawString(text, x, y);
        g2.setFont(old);
    }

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
}
