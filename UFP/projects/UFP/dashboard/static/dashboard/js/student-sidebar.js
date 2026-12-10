document.addEventListener('DOMContentLoaded', function() {
    const sidebar = document.getElementById('studentSidebar');
    const sidebarToggleBtn = document.getElementById('sidebarToggleBtn');
    const sidebarBackdrop = document.getElementById('sidebarBackdrop');
    
    function isMobile() {
        return window.innerWidth <= 991.98;
    }
    
    function closeSidebarMobile() {
        sidebar.classList.remove('mobile-visible');
        sidebarBackdrop.classList.remove('mobile-visible');
        document.body.classList.remove('sidebar-open');
    }
    
    sidebarToggleBtn.addEventListener('click', function() {
        if (isMobile()) {
            sidebar.classList.toggle('mobile-visible');
            sidebarBackdrop.classList.toggle('mobile-visible');
            document.body.classList.toggle('sidebar-open');
        } else {
            if (sidebar.classList.contains('collapsed')) {
                sidebar.classList.remove('collapsed');
            } else {
                sidebar.classList.add('collapsed');
            }
        }
    });
    
    sidebarBackdrop.addEventListener('click', closeSidebarMobile);
    
    window.addEventListener('resize', function() {
        if (!isMobile()) {
            closeSidebarMobile();
            sidebar.classList.remove('mobile-visible');
            sidebarBackdrop.classList.remove('mobile-visible');
            document.body.classList.remove('sidebar-open');
            sidebar.classList.remove('collapsed');
        }
    });
    
    const navLinks = sidebar.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        const text = link.querySelector('.sidebar-text');
        if (text) {
            link.setAttribute('data-title', text.textContent.trim());
        }
    });
    
    navLinks.forEach(link => {
        link.addEventListener('click', function() {
            if (isMobile()) {
                closeSidebarMobile();
            }
        });
    });
    
    if (!isMobile()) {
        sidebar.classList.remove('collapsed');
    }
});