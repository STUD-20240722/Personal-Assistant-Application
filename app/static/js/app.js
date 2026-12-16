// Device-local date/time helpers and local event reminder presentation.

document.addEventListener('DOMContentLoaded', () => {
  const offset = String(new Date().getTimezoneOffset());
  document.querySelectorAll('[data-device-time-form] input[name="device_timezone_offset"]').forEach((field) => {
    field.value = offset;
  });

  const stack = document.getElementById('notification-stack');
  const permissionButton = document.getElementById('enable-browser-notifications');
  const permissionStatus = document.getElementById('notification-permission-status');

  if (permissionButton && 'Notification' in window) {
    const updatePermissionText = () => {
      if (permissionStatus) {
        permissionStatus.textContent = Notification.permission === 'granted'
          ? 'Browser notifications are enabled.'
          : Notification.permission === 'denied'
            ? 'Browser notifications are blocked in browser settings; in-app reminders will still appear.'
            : 'Permission has not been granted yet.';
      }
    };
    updatePermissionText();
    permissionButton.addEventListener('click', async () => {
      try {
        await Notification.requestPermission();
        updatePermissionText();
      } catch (_) {
        if (permissionStatus) permissionStatus.textContent = 'Could not request browser notification permission.';
      }
    });
  } else if (permissionButton) {
    permissionButton.disabled = true;
    if (permissionStatus) permissionStatus.textContent = 'This browser does not support the Notification API.';
  }

  if (!stack || !stack.dataset.pendingUrl || !stack.dataset.readUrlTemplate) return;
  const seenThisPage = new Set();

  const showReminder = (item) => {
    if (seenThisPage.has(item.id)) return;
    seenThisPage.add(item.id);

    const banner = document.createElement('div');
    banner.className = 'local-reminder-banner';
    const title = document.createElement('strong');
    title.textContent = 'Event reminder';
    const body = document.createElement('span');
    const eventDate = new Date(item.event_datetime);
    body.textContent = `${item.title} · ${eventDate.toLocaleString()}`;
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'reminder-dismiss';
    close.setAttribute('aria-label', 'Dismiss reminder');
    close.textContent = '×';
    close.addEventListener('click', () => banner.remove());
    banner.append(title, body, close);
    stack.appendChild(banner);

    if ('Notification' in window && Notification.permission === 'granted') {
      try { new Notification('Event reminder', { body: `${item.title} · ${eventDate.toLocaleString()}` }); } catch (_) { /* in-app banner remains available */ }
    }

    const readUrl = stack.dataset.readUrlTemplate.replace('__ID__', encodeURIComponent(item.id));
    fetch(readUrl, { method: 'POST', credentials: 'same-origin' }).catch(() => {
      // If acknowledgement fails, the reminder may appear again on the next poll.
    });
  };

  const poll = async () => {
    try {
      const response = await fetch(stack.dataset.pendingUrl, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      if (!response.ok) return;
      const items = await response.json();
      items.forEach(showReminder);
    } catch (_) {
      // Offline operation continues; the next poll or page load will retry.
    }
  };
  poll();
  window.setInterval(poll, 3000);
});
