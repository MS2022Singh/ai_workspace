from pathlib import Path
p = Path("ui/tool_registry.js")
src = p.read_text(encoding="utf-8")

# Make the boot function more robust — retry loading on any panel activation
old_boot = """  function boot() {
    // Load when nav item clicked
    document.querySelectorAll('.nav-item').forEach(item => {
      item.addEventListener('click', () => {
        if (item.dataset && item.dataset.target === 'panel-registry') {
          setTimeout(() => window.registryLoadTools(), 150);
        }
      });
    });

    // Load if already active on page open
    if (panelIsActive()) {
      setTimeout(() => window.registryLoadTools(), 200);
    }

    // Watch for the panel getting the .active class
    const obs = new MutationObserver(() => {
      if (panelIsActive()) window.registryLoadTools();
    });
    const panel = document.getElementById('panel-registry');
    if (panel) obs.observe(panel, { attributes: true, attributeFilter: ['class', 'style'] });

    console.log('[Tool Registry] Ready');
  }"""

new_boot = """  function boot() {
    // Global click delegation — catches nav clicks even if re-rendered
    document.body.addEventListener('click', (e) => {
      const navItem = e.target.closest('.nav-item');
      if (navItem && navItem.dataset && navItem.dataset.target === 'panel-registry') {
        setTimeout(() => window.registryLoadTools(), 200);
      }
    }, true);

    // Watch for panel becoming active (any attribute change)
    const obs = new MutationObserver(() => {
      if (panelIsActive()) window.registryLoadTools();
    });
    const panel = document.getElementById('panel-registry');
    if (panel) obs.observe(panel, { attributes: true, attributeFilter: ['class', 'style'] });

    // Also watch the whole body for the panel appearing
    const bodyObs = new MutationObserver(() => {
      if (panelIsActive()) window.registryLoadTools();
    });
    bodyObs.observe(document.body, { childList: true, subtree: true });

    // If already active, load now
    if (panelIsActive()) {
      setTimeout(() => window.registryLoadTools(), 300);
    }

    // Watchdog: check every 2 seconds if panel is active and list is still "Loading..."
    setInterval(() => {
      if (panelIsActive()) {
        const list = document.getElementById('registry-list');
        if (list && list.textContent.trim().startsWith('Loading')) {
          window.registryLoadTools();
        }
      }
    }, 2000);

    console.log('[Tool Registry] Ready (with watchdog)');
  }"""

if old_boot in src:
    src = src.replace(old_boot, new_boot)
    p.write_text(src, encoding="utf-8")
    print("✅ tool_registry.js: added watchdog + click delegation")
else:
    print("⚠️ boot function pattern not matched")
