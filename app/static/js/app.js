// Stage 1 needs no client-side business logic. Device-local date/time helpers will be
// added with the scheduling and event modules, where forms can submit ISO offsets.

// Attach the browser's current device offset to datetime-local forms. The server
// stores the submitted local time with this offset instead of assuming server time.
document.addEventListener('DOMContentLoaded', () => {
  const offset = String(new Date().getTimezoneOffset());
  document.querySelectorAll('[data-device-time-form] input[name="device_timezone_offset"]').forEach((field) => {
    field.value = offset;
  });
});
