package org.example;

import db.DatabaseConnection;
import ui.LoginPage;

public class Main {
    public static void main(String[] args) {
        DatabaseConnection.initialize();
        new LoginPage().setVisible(true);
    }
}

