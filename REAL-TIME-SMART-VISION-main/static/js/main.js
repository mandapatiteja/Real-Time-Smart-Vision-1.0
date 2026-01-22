// Theme Toggle Logic
document.addEventListener('DOMContentLoaded', () => {
    const themeToggle = document.getElementById('themeToggle');
    const themeIcon = themeToggle ? themeToggle.querySelector('.theme-icon') : null;
    const body = document.body;

    // Check for saved theme preference
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme === 'light') {
        body.classList.add('light-theme');
        if (themeIcon) themeIcon.textContent = '☀️';
    }

    if (themeToggle) {
        themeToggle.addEventListener('click', () => {
            body.classList.toggle('light-theme');
            
            const isLight = body.classList.contains('light-theme');
            localStorage.setItem('theme', isLight ? 'light' : 'dark');
            
            if (themeIcon) {
                themeIcon.textContent = isLight ? '☀️' : '🌙';
            }
        });
    }
});

async function analyzeImage() {
    // ... existing code ...
    // Do NOT call /api/analyze here to avoid running heavy analysis synchronously.
    // Save only the uploaded file path and let the results page trigger full analysis on demand.
    localStorage.setItem('imagePath', uploadedFilePath);
    // Remove any previous analysis results for this image
    localStorage.removeItem('analysisResults');
    // Redirect to results page (user will click to run full analysis)
    window.location.href = '/results';
}
