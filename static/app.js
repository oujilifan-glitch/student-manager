(() => {
  // 1. Delete confirmation without inline onclick handlers
  document.querySelectorAll('.js-delete-form').forEach((form) => {
    form.addEventListener('submit', (event) => {
      const name = form.dataset.studentName || '';
      const id = form.dataset.studentId || '';
    if (!window.confirm(`确定删除学生「${name}」（学号 ${id}）吗？`)) {
        event.preventDefault();
      }
    });
  });

  // 2. Quick-select student into the Add Score form
  const studentSelect = document.getElementById('score-student-id');
  const subjectInput = document.getElementById('score-subject');
  document.querySelectorAll('.js-pick-student').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!studentSelect) return;
      studentSelect.value = btn.dataset.studentId || '';
      studentSelect.dispatchEvent(new Event('change', { bubbles: true }));
      if (subjectInput) subjectInput.focus();
    });
  });

  // 3. Client-side table filtering by student ID or name
  const filterInput = document.getElementById('student-filter');
  const tableBody = document.querySelector('#students-table tbody');
  const filterEmpty = document.getElementById('filter-empty');
  const filterStatus = document.getElementById('filter-status');
  if (filterInput && tableBody) {
    filterInput.addEventListener('input', () => {
      const query = filterInput.value.trim().toLowerCase();
      let visibleCount = 0;
      tableBody.querySelectorAll('tr').forEach((row) => {
        const matches = !query || (row.dataset.search || '').includes(query);
        row.hidden = !matches;
        if (matches) visibleCount += 1;
      });
      filterEmpty.hidden = visibleCount > 0;
      filterStatus.textContent = visibleCount ? `显示 ${visibleCount} 条记录。` : filterEmpty.textContent;
    });
  }

  // 4. Sync aria-invalid / aria-describedby with :user-invalid (with fallback)
  const linkError = (el, shown) => {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const ids = (el.getAttribute('aria-describedby') || '')
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) el.setAttribute('aria-describedby', ids.join(' '));
    else el.removeAttribute('aria-describedby');
  };

  const supportsUserInvalid = CSS.supports('selector(:user-invalid)');
  const dirtyState = new WeakMap();
  const announcer = document.createElement('div');
  announcer.setAttribute('aria-live', 'polite');
  announcer.className = 'visually-hidden';
  document.body.append(announcer);
  let announceTimer;

  const announceError = (el) => {
    const errorEl = el.dataset.error && document.getElementById(el.dataset.error);
    if (!errorEl) return;
    clearTimeout(announceTimer);
    announcer.textContent = '';
    announceTimer = setTimeout(() => {
      announcer.textContent = errorEl.textContent.trim();
    }, 400);
  };

  const syncField = (el, announce = false) => {
    if (!el.matches?.('[data-validate-form] input, [data-validate-form] select')) return;
    const isInvalid = supportsUserInvalid
      ? el.matches(':user-invalid')
      : Boolean(dirtyState.get(el) && !el.validity.valid);

    if (!supportsUserInvalid && dirtyState.get(el)) {
      el.classList.toggle('user-invalid-fallback', isInvalid);
      el.classList.toggle('user-valid-fallback', !isInvalid);
    }
    el.setAttribute('aria-invalid', isInvalid ? 'true' : 'false');
    linkError(el, isInvalid);
    if (isInvalid && announce) announceError(el);
  };

  document.querySelectorAll('[data-validate-form] input, [data-validate-form] select')
    .forEach((el) => el.setAttribute('aria-invalid', 'false'));

  document.addEventListener('blur', (e) => {
    if (!supportsUserInvalid && e.target.matches?.('[data-validate-form] input, [data-validate-form] select')) {
      dirtyState.set(e.target, true);
    }
    syncField(e.target, true);
  }, true);

  document.addEventListener('input', (e) => syncField(e.target));
  document.addEventListener('change', (e) => syncField(e.target, true), true);
  document.addEventListener('invalid', (e) => {
    if (!supportsUserInvalid) dirtyState.set(e.target, true);
    syncField(e.target);
  }, true);

  // Prevent double-submission after valid submit
  document.querySelectorAll('[data-validate-form], .js-delete-form').forEach((form) => {
    form.addEventListener('submit', (event) => {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (event.defaultPrevented) return;
      if (submitBtn.disabled) {
        event.preventDefault();
      } else {
        submitBtn.disabled = true;
        submitBtn.dataset.submitted = '';
      }
    });
  });
  window.addEventListener('pageshow', () => {
    document.querySelectorAll('button[data-submitted]').forEach((button) => {
      button.disabled = false;
      delete button.dataset.submitted;
    });
  });
})();
