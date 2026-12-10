document.addEventListener('DOMContentLoaded', function () {
    const sidebar = document.getElementById('studentSidebar');
    const toggleBtn = document.getElementById('sidebarToggleBtn');
    const desktop = window.matchMedia('(min-width: 992px)');

    toggleBtn.addEventListener('click', function () {
        if (desktop.matches) {
            toggleBtn.classList.toggle('active', sidebar.classList.toggle('collapsed'));
        } else {
            bootstrap.Offcanvas.getOrCreateInstance(sidebar).toggle();
        }
    });
    sidebar.addEventListener('show.bs.offcanvas', () => toggleBtn.classList.add('active'));
    sidebar.addEventListener('hide.bs.offcanvas', () => toggleBtn.classList.remove('active'));
    desktop.addEventListener('change', function () {
        bootstrap.Offcanvas.getInstance(sidebar)?.hide();
        sidebar.classList.remove('collapsed');
        toggleBtn.classList.remove('active');
    });
});
