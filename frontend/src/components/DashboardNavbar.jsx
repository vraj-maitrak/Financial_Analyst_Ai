import React, { useState, useEffect, useCallback } from 'react';

/* All possible nav items — visibility is determined by DOM presence */
const ALL_NAV_ITEMS = [
    { id: 'home',                 label: 'Dashboard',              icon: '🏠' }, // Permanent when data exists
    { id: 'fd-metrics',           label: 'Key Metrics',            icon: '🔍' },
    { id: 'fd-insights',          label: 'Data Insights',          icon: '📊' },
    { id: 'fd-summary',           label: 'Executive Summary',      icon: '📋' },
    { id: 'fd-risks',             label: 'Risks & Opportunities',  icon: '⚠️' },
    { id: 'fd-actions',           label: 'Actions',                icon: '🚀' },
    { id: 'fd-alerts',            label: 'Smart Alerts',           icon: '🔔' },
    { id: 'fd-benchmark',         label: 'Benchmarks',             icon: '🏆' },
    { id: 'fd-period-comparison', label: 'Period Comparison',      icon: '📅' },
    { id: 'fd-file-compare',      label: 'File Comparison',        icon: '📂' },
];

function DashboardNavbar({ onCollapse, hasData }) {
    const [activeSection, setActiveSection] = useState('');
    const [darkMode, setDarkMode]           = useState(() => localStorage.getItem('theme') === 'dark');
    const [collapsed, setCollapsed]         = useState(() => localStorage.getItem('sidebarCollapsed') === 'true');
    const [visibleItems, setVisibleItems]   = useState([]);

    // Dark mode
    useEffect(() => {
        const html = document.documentElement;
        darkMode ? html.setAttribute('data-theme', 'dark') : html.removeAttribute('data-theme');
        localStorage.setItem('theme', darkMode ? 'dark' : 'light');
    }, [darkMode]);

    useEffect(() => {
        if (localStorage.getItem('theme') === 'dark')
            document.documentElement.setAttribute('data-theme', 'dark');
    }, []);

    // Collapse
    useEffect(() => {
        localStorage.setItem('sidebarCollapsed', String(collapsed));
        onCollapse?.(collapsed);
    }, [collapsed, onCollapse]);

    // Only show nav items whose section element EXISTS in the DOM
    useEffect(() => {
        const checkVisibility = () => {
            const items = ALL_NAV_ITEMS.filter(item =>
                item.id === 'home' ? hasData : document.getElementById(item.id) !== null
            );
            
            setVisibleItems(prev => {
                const prevIds = prev.map(i => i.id).join(',');
                const newIds  = items.map(i => i.id).join(',');
                return prevIds === newIds ? prev : items;
            });
        };

        const t1 = setTimeout(checkVisibility, 200);
        const t2 = setTimeout(checkVisibility, 1000);
        const interval = setInterval(checkVisibility, 2000);

        const observer = new MutationObserver(checkVisibility);
        observer.observe(document.body, { childList: true, subtree: true });

        return () => {
            clearTimeout(t1); clearTimeout(t2);
            clearInterval(interval); observer.disconnect();
        };
    }, [hasData]);

    // IntersectionObserver for active section highlight
    useEffect(() => {
        if (visibleItems.length === 0) return;
        const observer = new IntersectionObserver(
            entries => entries.forEach(e => { if (e.isIntersecting) setActiveSection(e.target.id); }),
            { rootMargin: '-80px 0px -55% 0px', threshold: 0.1 }
        );
        const timer = setTimeout(() => {
            visibleItems.forEach(({ id }) => {
                const el = document.getElementById(id);
                if (el) observer.observe(el);
            });
        }, 300);
        return () => { clearTimeout(timer); observer.disconnect(); };
    }, [visibleItems]);

    const scrollTo = useCallback((id) => {
        if (id === 'home') {
            window.scrollTo({ top: 0, behavior: 'smooth' });
            setActiveSection('home');
            return;
        }
        const el = document.getElementById(id);
        if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'start' });
            setActiveSection(id);
        }
    }, []);

    const scrollToTop = useCallback(() => {
        window.scrollTo({ top: 0, behavior: 'smooth' });
        setActiveSection('home');
    }, []);

    return (
        <nav
            className={`dnav ${collapsed ? 'dnav--collapsed' : ''}`}
            id="dashboard-navbar"
        >
            <button
                className="dnav__collapse-btn"
                onClick={() => setCollapsed(c => !c)}
                title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
                <span className="dnav__collapse-arrow">☰</span>
            </button>

            <div className="dnav__inner">
                <button className="dnav__brand" onClick={scrollToTop} title="Scroll to top">
                    <span className="dnav__brand-icon">📊</span>
                    <div className="dnav__brand-text">
                        <span className="dnav__brand-title">FinanceAI</span>
                        <span className="dnav__brand-sub">Dashboard</span>
                    </div>
                </button>

                <ul className="dnav__links">
                    {visibleItems.map(({ id, label, icon }) => (
                        <li key={id}>
                            <button
                                className={`dnav__link ${activeSection === id ? 'dnav__link--active' : ''}`}
                                onClick={() => scrollTo(id)}
                                title={collapsed ? label : undefined}
                            >
                                <span className="dnav__link-icon">{icon}</span>
                                <span className="dnav__link-label">{label}</span>
                            </button>
                        </li>
                    ))}
                </ul>

                <div className="dnav__bottom">
                    <button
                        className="dark-mode-toggle"
                        onClick={() => setDarkMode(d => !d)}
                        title={darkMode ? 'Switch to light' : 'Switch to dark'}
                    >
                        <span className="dmt-icon">{darkMode ? '☀️' : '🌙'}</span>
                        <span className="dmt-label">{darkMode ? 'Light Mode' : 'Dark Mode'}</span>
                    </button>
                    <div className="dnav__version">FinanceAI v2.0</div>
                </div>
            </div>
        </nav>
    );
}

export default DashboardNavbar;
