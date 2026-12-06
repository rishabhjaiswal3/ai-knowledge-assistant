/*
 * Knowledge Assistant embed widget.
 * Usage on any website:
 *   <script src="https://YOUR-APP/embed.js" data-token="ASSISTANT_TOKEN" async></script>
 * Adds a chat button (bottom-right) that opens the organization's assistant in an iframe.
 * Only the public assistant token is used — no account or session data.
 */
(function () {
  var script = document.currentScript;
  if (!script) return;
  var token = script.getAttribute('data-token');
  if (!token) { console.error('[assistant] data-token is missing'); return; }
  var origin = new URL(script.src).origin;
  var title = script.getAttribute('data-title') || 'Ask a question';

  var button = document.createElement('button');
  button.type = 'button';
  button.setAttribute('aria-label', title);
  button.textContent = '💬 ' + title;
  button.style.cssText =
    'position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px 18px;border:0;border-radius:999px;' +
    'background:#4f46e5;color:#fff;font:600 14px system-ui,sans-serif;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.2)';

  var frame = document.createElement('iframe');
  frame.src = origin + '/a/' + encodeURIComponent(token) + '?embed=1';
  frame.title = title;
  frame.setAttribute('referrerpolicy', 'no-referrer');
  frame.style.cssText =
    'position:fixed;right:20px;bottom:76px;z-index:2147483647;width:min(400px,calc(100vw - 40px));' +
    'height:min(600px,calc(100vh - 110px));border:1px solid #dde1e7;border-radius:14px;background:#fff;' +
    'box-shadow:0 12px 40px rgba(0,0,0,.25);display:none';

  button.addEventListener('click', function () {
    var open = frame.style.display !== 'none';
    frame.style.display = open ? 'none' : 'block';
    button.textContent = open ? '💬 ' + title : '✕ Close';
  });

  document.body.appendChild(frame);
  document.body.appendChild(button);
})();
