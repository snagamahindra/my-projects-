package db;

import java.sql.*;

public class DatabaseConnection {

    private static final String URL = "jdbc:sqlite:users.db";

    public static Connection getConnection() {
        try {
            Class.forName("org.sqlite.JDBC");
            return DriverManager.getConnection(URL);
        } catch (Exception e) {
            e.printStackTrace();
            return null;
        }
    }

    public static void initialize() {
        try (Connection con = getConnection();
             Statement st = con.createStatement()) {

            // -------------------------
            // 1. CREATE TABLE IF NOT EXISTS
            // -------------------------
            String createTable = """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    username TEXT UNIQUE,
                    password TEXT,
                    age INTEGER,
                    occupation TEXT,
                    jobType TEXT,
                    monthlyIncome INTEGER,
                    investAmount INTEGER,
                    goal TEXT,
                    duration INTEGER,
                    riskLevel TEXT,
                    hasDebt TEXT DEFAULT 'No',
                    debtAmount INTEGER DEFAULT 0
                )
            """;
            st.execute(createTable);

            // -------------------------
            // 2. UPGRADE OLD COLUMNS (REAL → INTEGER)
            // -------------------------
            ensureIntegerColumn(con, "users", "monthlyIncome");
            ensureIntegerColumn(con, "users", "investAmount");
            ensureIntegerColumn(con, "users", "debtAmount");

            // -------------------------
            // 3. ADD MISSING COLUMNS (if old DB)
            // -------------------------
            addColumnIfMissing(con, "users", "hasDebt", "TEXT DEFAULT 'No'");
            addColumnIfMissing(con, "users", "debtAmount", "INTEGER DEFAULT 0");

        } catch (SQLException e) {
            e.printStackTrace();
        }
    }

    // ==================================================
    // AUTO-MIGRATE COLUMN TYPE TO INTEGER
    // ==================================================
    private static void ensureIntegerColumn(Connection con, String table, String column) {
        try (Statement st = con.createStatement()) {

            ResultSet rs = st.executeQuery("PRAGMA table_info(" + table + ");");

            String currentType = null;

            while (rs.next()) {
                if (rs.getString("name").equalsIgnoreCase(column)) {
                    currentType = rs.getString("type").toUpperCase();
                    break;
                }
            }

            // Already INTEGER → OK
            if ("INTEGER".equals(currentType)) {
                return;
            }

            // If REAL or TEXT → migrate table
            if (currentType != null && !currentType.equals("INTEGER")) {
                System.out.println("Migrating column " + column + " to INTEGER...");

                migrateTableToInteger(con, table, column);
            }

        } catch (SQLException e) {
            e.printStackTrace();
        }
    }

    // ==================================================
    // MIGRATE REAL → INTEGER USING SAFE TABLE REBUILD
    // ==================================================
    private static void migrateTableToInteger(Connection con, String table, String column) {
        try (Statement st = con.createStatement()) {

            // 1. Rename existing table
            st.execute("ALTER TABLE " + table + " RENAME TO " + table + "_old;");

            // 2. Recreate table with correct INTEGER columns
            String newTable = """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    username TEXT UNIQUE,
                    password TEXT,
                    age INTEGER,
                    occupation TEXT,
                    jobType TEXT,
                    monthlyIncome INTEGER,
                    investAmount INTEGER,
                    goal TEXT,
                    duration INTEGER,
                    riskLevel TEXT,
                    hasDebt TEXT DEFAULT 'No',
                    debtAmount INTEGER DEFAULT 0
                );
            """;

            st.execute(newTable);

            // 3. Copy data from old table → new table (SQLite auto-converts REAL→INTEGER)
            String copy = """
                INSERT INTO users (id, name, username, password, age, occupation, jobType, 
                                    monthlyIncome, investAmount, goal, duration, riskLevel, 
                                    hasDebt, debtAmount)
                SELECT id, name, username, password, age, occupation, jobType,
                       CAST(monthlyIncome AS INTEGER),
                       CAST(investAmount AS INTEGER),
                       goal, duration, riskLevel,
                       hasDebt,
                       CAST(debtAmount AS INTEGER)
                FROM users_old;
            """;

            st.execute(copy);

            // 4. Drop old table
            st.execute("DROP TABLE users_old;");

            System.out.println("Migration complete: column " + column + " is now INTEGER.");

        } catch (SQLException e) {
            e.printStackTrace();
        }
    }

    // ==================================================
    // ADD COLUMN IF NOT EXISTS
    // ==================================================
    private static void addColumnIfMissing(Connection con, String table, String column, String definition) {
        try (Statement st = con.createStatement()) {

            boolean exists = false;
            ResultSet rs = st.executeQuery("PRAGMA table_info(" + table + ");");

            while (rs.next()) {
                if (rs.getString("name").equalsIgnoreCase(column)) {
                    exists = true;
                    break;
                }
            }

            if (!exists) {
                st.execute("ALTER TABLE " + table + " ADD COLUMN " + column + " " + definition);
                System.out.println("Added missing column: " + column);
            }

        } catch (SQLException e) {
            e.printStackTrace();
        }
    }
}
