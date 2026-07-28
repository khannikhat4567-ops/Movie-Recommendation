// Smooth scrolling for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener("click", function(e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute("href"));
        if (target) {
            target.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });
        }
    });
});

// Auto-scroll movie carousel
const slider = document.querySelector(".movie-slider");
if (slider) {
    let scrollAmount = 0;
    let intervalId;

    function startAutoScroll() {
        intervalId = setInterval(() => {
            scrollAmount += 305;
            if (scrollAmount >= slider.scrollWidth - slider.clientWidth) {
                scrollAmount = 0;
            }
            slider.scrollTo({
                left: scrollAmount,
                behavior: "smooth"
            });
        }, 3000);
    }

    function stopAutoScroll() {
        clearInterval(intervalId);
    }

    startAutoScroll();

    slider.addEventListener("mouseenter", stopAutoScroll);
    slider.addEventListener("mouseleave", startAutoScroll);
}

// Flash message auto-dismiss
document.addEventListener('DOMContentLoaded', function() {
    const flashMessages = document.querySelectorAll('.flash-message');
    flashMessages.forEach(msg => {
        setTimeout(() => {
            msg.style.transition = 'opacity 0.5s';
            msg.style.opacity = '0';
            setTimeout(() => msg.remove(), 500);
        }, 5000);
    });
});

// Navbar scroll effect
const nav = document.querySelector('nav');
if (nav) {
    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            nav.style.background = 'rgba(0, 0, 0, 0.95)';
            nav.style.boxShadow = '0 4px 20px rgba(0, 0, 0, 0.5)';
        } else {
            nav.style.background = 'rgba(0, 0, 0, 0.8)';
            nav.style.boxShadow = 'none';
        }
    });
}

// Lazy loading for images
document.addEventListener('DOMContentLoaded', function() {
    const images = document.querySelectorAll('img[loading="lazy"]');
    if ('loading' in HTMLImageElement.prototype) {
        // Browser supports native lazy loading
        images.forEach(img => {
            img.src = img.dataset.src || img.src;
        });
    } else {
        // Fallback - load all images
        images.forEach(img => {
            img.src = img.dataset.src || img.src;
        });
    }
});

// Global image error handler - replace broken images with placeholder
document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('img').forEach(img => {
        img.addEventListener('error', function() {
            if (!this.dataset.fallback) {
                this.dataset.fallback = 'true';
                this.src = '/static/images/poster-placeholder.svg';
            }
        });
    });
});

// Utility: encode URI component for safe URLs
function safeEncode(str) {
    return encodeURIComponent(str);
}

// Add to favorites function (global)
function addToFavorites(title, btn) {
    fetch('/favorite/' + safeEncode(title), { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                if (btn) {
                    btn.classList.add('favorited');
                    btn.innerHTML = '❤ Favorited';
                }
            }
            if (data.message) {
                showToast(data.message, data.success ? 'success' : 'error');
            }
        })
        .catch(err => showToast('Error adding to favorites', 'error'));
}

// Toast notification system
function showToast(message, type = 'success') {
    const container = document.querySelector('.flash-container') || createToastContainer();
    const toast = document.createElement('div');
    toast.className = `flash-message flash-${type}`;
    toast.innerHTML = `${message} <button class="flash-close" onclick="this.parentElement.remove()">&times;</button>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.transition = 'opacity 0.5s';
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 500);
    }, 4000);
}

function createToastContainer() {
    const container = document.createElement('div');
    container.className = 'flash-container';
    document.body.appendChild(container);
    return container;
}

console.log('CineAI - Movie Recommendation System loaded!');
