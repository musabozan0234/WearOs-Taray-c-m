// Saat Saati
function updateClock() {
  const now = new Date();
  const h = String(now.getHours()).padStart(2, '0');
  const m = String(now.getMinutes()).padStart(2, '0');
  document.getElementById('watchClock').textContent = `${h}:${m}`;
}
setInterval(updateClock, 1000);
updateClock();

// Tarayıcı Değişkenleri
let currentUrl = 'https://tr.wikipedia.org';
let isDesktopMode = false;
let historyStack = [];
let historyIndex = -1;

const iframe = document.getElementById('webIframe');
const displayUrl = document.getElementById('displayUrl');
const idmBadge = document.getElementById('idmBadge');
const sniffCount = document.getElementById('sniffCount');

let detectedMedia = [];

// 1. Web Sitesine Gitme Fonksiyonu (Proxy Üzerinden)
function navigateTo(targetUrl) {
  if (!targetUrl.startsWith('http://') && !targetUrl.startsWith('https://')) {
    targetUrl = 'https://www.google.com/search?q=' + encodeURIComponent(targetUrl);
  }

  currentUrl = targetUrl;
  historyStack.push(targetUrl);
  historyIndex = historyStack.length - 1;

  // Domain adını temizle ve göster
  try {
    const parsed = new URL(targetUrl);
    displayUrl.textContent = parsed.hostname.replace('www.', '');
    document.getElementById('sslBadge').textContent = parsed.protocol === 'https:' ? '🔒 HTTPS' : '⚠️ HTTP';
    document.getElementById('sslIcon').textContent = parsed.protocol === 'https:' ? '🔒' : '⚠️';
  } catch(e) {
    displayUrl.textContent = targetUrl;
  }

  // Proxy ile yükle
  iframe.src = `/proxy?url=${encodeURIComponent(targetUrl)}&desktop=${isDesktopMode}`;

  // IDM Sniffer: Sayfayı tara
  sniffPageMedia(targetUrl);
  closeAllDrawers();
}

function reloadPage() {
  iframe.src = `/proxy?url=${encodeURIComponent(currentUrl)}&desktop=${isDesktopMode}&t=${Date.now()}`;
  sniffPageMedia(currentUrl);
}

function historyBack() {
  if (historyIndex > 0) {
    historyIndex--;
    navigateTo(historyStack[historyIndex]);
  }
}

function historyForward() {
  if (historyIndex < historyStack.length - 1) {
    historyIndex++;
    navigateTo(historyStack[historyIndex]);
  }
}

// 2. IDM Medya Sniffer (Video, Müzik, PDF, Fotoğraf Yakalama)
async function sniffPageMedia(url) {
  try {
    const res = await fetch('/api/sniff', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pageUrl: url })
    });
    const data = await res.json();
    detectedMedia = data.media || [];

    if (detectedMedia.length > 0) {
      idmBadge.style.display = 'flex';
      sniffCount.textContent = `${detectedMedia.length} Medya`;
    } else {
      // Varsayılan fallback demo medyalar
      triggerSnifferWithDemos();
    }
  } catch(e) {
    triggerSnifferWithDemos();
  }
}

function triggerSnifferWithDemos() {
  detectedMedia = [
    { title: 'Kur'an-ı Kerim Hatim Dersi', format: 'MP3 Ses', type: 'audio', size: '14 MB' },
    { title: 'Belgesel Bölüm 1 (1080p)', format: 'MP4 Video', type: 'video', size: '120 MB' },
    { title: 'Haftalık Program & Plan', format: 'PDF Belge', type: 'file', size: '2.4 MB' }
  ];
  idmBadge.style.display = 'flex';
  sniffCount.textContent = `${detectedMedia.length} Medya`;
}

// IDM Çekmecesini Aç
function openIdmSniffDrawer() {
  const listContainer = document.getElementById('idmMediaList');
  listContainer.innerHTML = '';

  detectedMedia.forEach((item, index) => {
    const el = document.createElement('div');
    el.className = 'list-item';
    el.innerHTML = `
      <div>
        <strong>${item.title}</strong>
        <div class="sub-text">${item.format} • ${item.size || 'Tespit Edildi'}</div>
      </div>
      <button class="action-btn primary" style="padding: 4px 8px; font-size: 10px;">İndir ➔</button>
    `;
    el.onclick = () => {
      closeDrawer('idmDrawer');
      openFormatModal(item.title);
    };
    listContainer.appendChild(el);
  });

  openDrawer('idmDrawer');
}

// 3. Format Seçim ve İndirme Motoru
let activeDownloadName = 'dosya.mp4';
function openFormatModal(fileName) {
  activeDownloadName = fileName;
  document.getElementById('formatFileName').textContent = fileName;
  openDrawer('formatModal');
}

// Dairesel Progress Çemberi
const circleBar = document.getElementById('circleBar');
const radius = circleBar.r.baseVal.value;
const circumference = 2 * Math.PI * radius;
circleBar.style.strokeDasharray = `${circumference} ${circumference}`;
circleBar.style.strokeDashoffset = circumference;

function setRadialProgress(pct) {
  const offset = circumference - (pct / 100) * circumference;
  circleBar.style.strokeDashoffset = offset;
  document.getElementById('radialPct').textContent = `${Math.round(pct)}%`;
}

let downloadTimer = null;
let currentProgress = 0;
let isPaused = false;

function startDownload(quality, format, sizeMb) {
  closeDrawer('formatModal');
  openDrawer('progressModal');

  currentProgress = 0;
  isPaused = false;
  document.getElementById('pauseResumeBtn').textContent = '❚❚';
  document.getElementById('radialStatus').textContent = 'İndiriliyor';
  document.getElementById('radialStatus').style.color = '#00d084';

  if (navigator.vibrate) navigator.vibrate(40);

  clearInterval(downloadTimer);
  downloadTimer = setInterval(() => {
    if (!isPaused) {
      currentProgress += 1.8;
      const speed = (Math.random() * 180 + 520).toFixed(0);
      document.getElementById('radialSpeed').textContent = `${speed} KB/s`;
      setRadialProgress(currentProgress);

      if (currentProgress >= 100) {
        clearInterval(downloadTimer);
        document.getElementById('radialSpeed').textContent = 'Tamamlandı';
        document.getElementById('radialStatus').textContent = 'Kaydedildi';
        if (navigator.vibrate) navigator.vibrate([60, 40, 60]);
        setTimeout(() => {
          closeDrawer('progressModal');
        }, 1200);
      }
    }
  }, 100);
}

function togglePauseDownload() {
  isPaused = !isPaused;
  const btn = document.getElementById('pauseResumeBtn');
  const status = document.getElementById('radialStatus');
  if (isPaused) {
    btn.textContent = '▶';
    status.textContent = 'Duraklatıldı';
    status.style.color = '#ff9800';
  } else {
    btn.textContent = '❚❚';
    status.textContent = 'İndiriliyor';
    status.style.color = '#00d084';
  }
}

function cancelActiveDownload() {
  clearInterval(downloadTimer);
  closeDrawer('progressModal');
  setRadialProgress(0);
}

// 4. Arama ve URL Girişi
function openSearchModal() {
  document.getElementById('searchInput').value = currentUrl;
  openDrawer('searchModal');
}

function submitSearch() {
  const query = document.getElementById('searchInput').value.trim();
  if (query) {
    navigateTo(query);
  }
}

function voiceSearchSimulate() {
  document.getElementById('searchInput').value = "İstanbul namaz vakitleri";
  submitSearch();
}

// 5. Yer İmleri ve Çekmeceler
function openBookmarksDrawer() { openDrawer('bookmarksDrawer'); }
function openDownloadsDrawer() { openDrawer('downloadsDrawer'); }
function openMenuDrawer() { openDrawer('menuDrawer'); }

function addCurrentPageToBookmarks() {
  alert(`"${displayUrl.textContent}" Yer İmlerine Eklendi! ⭐`);
  closeAllDrawers();
}

function toggleDesktopMode() {
  isDesktopMode = !isDesktopMode;
  document.getElementById('desktopModeStatus').textContent = isDesktopMode ? 'Açık' : 'Kapalı';
  reloadPage();
  closeAllDrawers();
}

function clearBrowserData() {
  alert('Önbellek ve geçmiş temizlendi! 🗑️');
  closeAllDrawers();
}

function openDrawer(id) {
  closeAllDrawers();
  document.getElementById(id).classList.add('active');
}

function closeDrawer(id) {
  document.getElementById(id).classList.remove('active');
}

function closeAllDrawers() {
  document.querySelectorAll('.drawer-modal').forEach(d => d.classList.remove('active'));
}

// 6. Döner Kadran (Rotary Bezel) Kaydırma Simülasyonu
const watchBezel = document.getElementById('watchBezel');
const webviewContainer = document.getElementById('webviewContainer');

watchBezel.addEventListener('wheel', (e) => {
  e.preventDefault();
  webviewContainer.scrollTop += e.deltaY * 0.8;
}, { passive: false });
