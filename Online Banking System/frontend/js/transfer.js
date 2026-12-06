// Transfer Form Handler
document.addEventListener('DOMContentLoaded', () => {
    loadUserAccounts();
    setupTransferForm();
    setupLogout();
    setupDashboardNavigation();
});

// Load user accounts into dropdown
async function loadUserAccounts() {
    try {
        const userId = getUserIdFromSession(); // Implement based on your session management
        const response = await fetch(`http://localhost:8080/api/accounts/user/${userId}`);
        
        if (response.ok) {
            const accounts = await response.json();
            populateAccountDropdown(accounts);
        }
    } catch (error) {
        console.error('Error loading accounts:', error);
    }
}

// Populate account dropdown
function populateAccountDropdown(accounts) {
    const fromAccount = document.getElementById('fromAccount');
    if (fromAccount) {
        accounts.forEach(account => {
            const option = document.createElement('option');
            option.value = account.id;
            option.textContent = `${account.accountNumber} - ${account.accountType} ($${account.balance})`;
            fromAccount.appendChild(option);
        });
    }
}

// Setup transfer form submission
function setupTransferForm() {
    const transferForm = document.getElementById('transferForm');
    if (transferForm) {
        transferForm.addEventListener('submit', async (e) => {
            e.preventDefault();

            const fromAccountId = document.getElementById('fromAccount').value;
            const toAccountNumber = document.getElementById('toAccount').value;
            const amount = document.getElementById('amount').value;
            const description = document.getElementById('description')?.value || '';

            try {
                const response = await fetch('http://localhost:8080/api/transactions', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        fromAccountId: fromAccountId,
                        toAccountNumber: toAccountNumber,
                        amount: amount,
                        description: description,
                        transactionType: 'TRANSFER',
                        status: 'PENDING'
                    })
                });

                if (response.ok) {
                    showTransferStatus('Transfer successful!', 'success');
                    transferForm.reset();
                    setTimeout(() => {
                        window.location.href = 'dashboard.html';
                    }, 2000);
                } else {
                    showTransferStatus('Transfer failed. Please try again.', 'error');
                }
            } catch (error) {
                console.error('Error:', error);
                showTransferStatus('An error occurred. Please try again.', 'error');
            }
        });
    }
}

// Show transfer status message
function showTransferStatus(message, type) {
    const statusDiv = document.getElementById('transferStatus');
    if (statusDiv) {
        statusDiv.textContent = message;
        statusDiv.className = type;
    }
}

// Setup logout button
function setupLogout() {
    const logoutBtn = document.getElementById('logout');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', () => {
            // Clear session and redirect to login
            localStorage.clear();
            window.location.href = 'index.html';
        });
    }
}

// Setup dashboard navigation
function setupDashboardNavigation() {
    const navLinks = document.querySelectorAll('.sidebar a');
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const targetId = link.getAttribute('href').substring(1);
            
            // Hide all sections
            document.querySelectorAll('.content-section').forEach(section => {
                section.classList.remove('active');
            });
            
            // Remove active class from all links
            navLinks.forEach(l => l.classList.remove('active'));
            
            // Show selected section
            const targetSection = document.getElementById(targetId);
            if (targetSection) {
                targetSection.classList.add('active');
            }
            link.classList.add('active');
        });
    });
}

// Get user ID from session (implement based on your authentication mechanism)
function getUserIdFromSession() {
    // This should be implemented based on your session management
    return localStorage.getItem('userId') || 1;
}
