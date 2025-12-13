// Lightweight localStorage-backed data store for applications.
// Stored under key "finassist_applications".

(function() {
  const STORAGE_KEY = 'finassist_applications';

  function readList() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (err) {
      console.error('Failed to read applications', err);
      return [];
    }
  }

  function writeList(list) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(list || []));
    } catch (err) {
      console.error('Failed to persist applications', err);
    }
  }

  function saveApplication(app) {
    if (!app || !app.id) return;
    const list = readList();
    list.push(app);
    writeList(list);
  }

  function getApplications() {
    return readList();
  }

  function getLatestApplication() {
    const list = readList();
    return list.length ? list[list.length - 1] : null;
  }

  function updateApplicationStatus(id, status) {
    if (!id) return;
    const list = readList();
    const idx = list.findIndex((a) => a.id === id);
    if (idx !== -1) {
      list[idx].status = status;
      writeList(list);
    }
  }

  // Expose globally.
  window.finassistDataStore = {
    saveApplication,
    getApplications,
    getLatestApplication,
    updateApplicationStatus
  };
})();

