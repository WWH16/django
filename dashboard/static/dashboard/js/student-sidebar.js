document.addEventListener('DOMContentLoaded', function() {
    const sidebar = document.getElementById('studentSidebar');
    const sidebarToggleBtn = document.getElementById('sidebarToggleBtn');
    const sidebarBackdrop = document.getElementById('sidebarBackdrop');

    function isMobile() {
        return window.innerWidth <= 991.98;
    }

    function setMobileOpen(open) {
        sidebar.classList.toggle('mobile-visible', open);
        sidebarBackdrop.classList.toggle('mobile-visible', open);
        document.body.classList.toggle('sidebar-open', open);
        sidebarToggleBtn.classList.toggle('active', open);
    }

    sidebarToggleBtn.addEventListener('click', function() {
        if (isMobile()) {
            setMobileOpen(!sidebar.classList.contains('mobile-visible'));
        } else {
            sidebarToggleBtn.classList.toggle('active', sidebar.classList.toggle('collapsed'));
        }
    });

    sidebarBackdrop.addEventListener('click', () => setMobileOpen(false));

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') setMobileOpen(false);
    });

    window.addEventListener('resize', function() {
        if (!isMobile()) {
            setMobileOpen(false);
            sidebar.classList.remove('collapsed');
        }
    });

    sidebar.querySelectorAll('.nav-link').forEach(link => {
        link.addEventListener('click', function() {
            if (isMobile()) setMobileOpen(false);
        });
    });
});
