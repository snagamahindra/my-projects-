package model;

public class RiskCalculator {

    /**
     * Calculates risk category based on updated integer-based profile inputs.
     *
     * @param age        user age (int)
     * @param income     monthly income (int, >= 0)
     * @param invest     investment amount (int, >= 0)
     * @param duration   duration in years (int, > 0)
     * @param jobType    "Public", "Private", or "N/A"
     * @param hasDebt    "Yes" or "No"
     * @param debtAmount debt amount (int, >= 0)
     * @return           "Low Risk", "Medium Risk", or "High Risk"
     */
    public static String getRiskCategory(
            int age,
            int income,
            int invest,
            int duration,
            String jobType,
            String hasDebt,
            int debtAmount
    ) {
        double score = 0;

        // ---------------- AGE ----------------
        if (age < 30) score += 25;
        else if (age < 45) score += 20;
        else if (age < 60) score += 15;
        else score += 10;

        // ---------------- INVEST / INCOME RATIO ----------------
        double ratio;
        if (income > 0) {
            ratio = (double) invest / income;
        } else {
            ratio = invest > 0 ? 1.0 : 0.0;  // If income = 0 and user invests, assume max risk ratio
        }

        if (ratio < 0.10) score += 5;
        else if (ratio < 0.25) score += 10;
        else if (ratio < 0.50) score += 15;
        else score += 20;

        // ---------------- DURATION ----------------
        if (duration > 10) score += 20;
        else if (duration > 5) score += 15;
        else score += 10;

        // ---------------- JOB TYPE ----------------
        if (jobType != null) {
            switch (jobType.trim().toLowerCase()) {
                case "public" -> score += 5;   // More stable job → slightly more risk-taking ability
                case "private" -> score += 3;
                case "n/a"    -> score += 0;
            }
        }

        // ---------------- DEBT IMPACT ----------------
        if ("Yes".equalsIgnoreCase(hasDebt)) {
            double debtRatio = (income > 0) ? (double) debtAmount / income : 1.0;

            if (debtRatio < 0.10) score += 0;
            else if (debtRatio < 0.30) score += 5;
            else if (debtRatio < 0.50) score += 10;
            else score += 15;
        }

        // ---------------- FINAL CATEGORY ----------------
        if (score <= 35) return "Low Risk";
        else if (score <= 60) return "Medium Risk";
        else return "High Risk";
    }
}
