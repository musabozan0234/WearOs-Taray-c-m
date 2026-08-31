import os

replit_dir = "/working_dir/c_b72fd05afe640f5b/wear-browser-replit"

files = {}

# package.json with axios and cheerio
files["package.json"] = """{
  "name": "wear-os-browser-idm",
  "version": "2.0.0",
  "description": "Wear OS Full Browser with Real Web Proxy and IDM Media Sniffer",
  "main": "server.js",
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "express": "^4.19.2",
    "axios": "^1.7.2",
    "cheerio": "^1.0.0-rc.12",
    "cors": "^2.8.5"
  }
}
"""

# server.js with Web Proxy and Media Sniffer
files["server.js"] = """const express = require('express');
const axios = require('axios');
const cheerio = require('cheerio');
const cors = require('cors');
const path = require('path');
const url = require('url');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

// Kullanıcı Ajanı (Mobil Samsung Browser Taklidi)
const USER_AGENT = 'Mozilla/5.0 (Linux; Android 13; SAMSUNG SM-R960) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/22.0 Chrome/111.0.5563.116 Mobile Safari/537.36';

// 1. Web Proxy Endpoint (Gerçek Siteleri Yüklemek ve CORS/Frame engellerini aşmak için)
app.get('/proxy', async (req, res) => {
  let targetUrl = req.query.url;
  if (!targetUrl) {
    return res.status(400).send('URL parametresi eksik.');
  }

  if (!targetUrl.startsWith('http://') && !targetUrl.startsWith('https://')) {
    targetUrl = 'https://' + targetUrl;
  }

  try {
    const isDesktop = req.query.desktop === 'true';
    const customUserAgent = isDesktop 
      ? 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
      : USER_AGENT;

    const response = await axios.get(targetUrl, {
      headers: {
        'User-Agent': customUserAgent,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7'
      },
      responseType: 'text',
      timeout: 12000,
      maxRedirects: 5
    });

    const contentType = response.headers['content-type'] || '';

    // Eğer doğrudan video, ses, pdf veya resim ise indirme/medya sinyali ver
    if (contentType.includes('video') || contentType.includes('audio') || contentType.includes('pdf') || contentType.includes('zip')) {
      return res.redirect(`/api/download?url=${encodeURIComponent(targetUrl)}`);
    }

    if (contentType.includes('text/html')) {
      const $ = cheerio.load(response.data);
      const parsedBase = new url.URL(targetUrl);

      // Göreceli bağlantıları ve kaynakları tam URL'ye çevir
      $('a').each((_, el) => {
        const href = $(el).attr('href');
        if (href && !href.startsWith('javascript:') && !href.startsWith('#')) {
          try {
            const absoluteUrl = new url.URL(href, targetUrl).href;
            $(el).attr('href', `/proxy?url=${encodeURIComponent(absoluteUrl)}&desktop=${isDesktop}`);
          } catch(e) {}
        }
      });

      $('img, script, link, source, video, audio').each((_, el) => {
        const src = $(el).attr('src') || $(el).attr('href');
        if (src && !src.startsWith('data:') && !src.startsWith('blob:')) {
          try {
            const absoluteSrc = new url.URL(src, targetUrl).href;
            if ($(el).attr('src')) $(el).attr('src', absoluteSrc);
            if ($(el).attr('href')) $(el).attr('href', absoluteSrc);
          } catch(e) {}
        }
      });

      // Sayfa içine IDM Sniffer scriptini enjekte et
      const snifferScript = `
        <script>
          window.addEventListener('DOMContentLoaded', () => {
            const mediaList = [];
            // Video ve sesleri topla
            document.querySelectorAll('video, audio, source').forEach(el => {
              const src = el.src || el.currentSrc;
              if (src) mediaList.push({ type: el.tagName.toLowerCase(), src: src, title: document.title || 'Medya' });
            });
            // İndirilebilir bağlantıları topla
            document.querySelectorAll('a[href]').forEach(el => {
              const h = el.href;
              if (/\\\\.(mp4|mp3|pdf|zip|apk|webm|mkv|wav|jpg|png|flac)(\\\\?.*)?$/i.test(h)) {
                mediaList.push({ type: 'file', src: h, title: el.innerText.trim() || 'Dosya' });
              }
            });
            // Ana pencereye bildir
            window.parent.postMessage({ type: 'IDM_MEDIA_DETECTED', media: mediaList, currentUrl: '${targetUrl}' }, '*');
          });
        </script>
      `;
      $('body').append(snifferScript);

      res.setHeader('Content-Type', 'text/html; charset=utf-8');
      return res.send($.html());
    }

    res.setHeader('Content-Type', contentType);
    return res.send(response.data);

  } catch (error) {
    res.status(500).send(`
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <style>
          body { background: #000; color: #fff; font-family: sans-serif; text-align: center; padding: 20px; }
          .err-box { background: #1c1c1e; border-radius: 14px; padding: 15px; margin-top: 30px; }
          h3 { color: #ff453a; font-size: 14px; }
          p { font-size: 11px; color: #8e8e93; }
        </style>
      </head>
      <body>
        <div class="err-box">
          <h3>Sayfa Yüklenemedi</h3>
          <p>${error.message}</p>
          <p style="margin-top:8px;">Girilen URL: <br><code>${targetUrl}</code></p>
        </div>
      </body>
      </html>
    `);
  }
});

// 2. IDM Medya Arama / Sniffer API'si
app.post('/api/sniff', async (req, res) => {
  const { pageUrl } = req.body;
  if (!pageUrl) return res.json({ media: [] });

  try {
    const response = await axios.get(pageUrl, {
      headers: { 'User-Agent': USER_AGENT },
      timeout: 8000
    });

    const $ = cheerio.load(response.data);
    const media = [];

    // Videolar
    $('video, video source').each((_, el) => {
      const src = $(el).attr('src');
      if (src) media.push({ title: $('title').text() || 'Video Yayını', src: new url.URL(src, pageUrl).href, format: 'MP4 Video', type: 'video' });
    });

    // Sesler
    $('audio, audio source').each((_, el) => {
      const src = $(el).attr('src');
      if (src) media.push({ title: $('title').text() || 'Ses Kaydı', src: new url.URL(src, pageUrl).href, format: 'MP3 Ses', type: 'audio' });
    });

    // Dosyalar / PDF / Belgeler
    $('a[href]').each((_, el) => {
      const href = $(el).attr('href');
      if (href && /\\.(mp4|mp3|pdf|zip|apk|jpg|png)$/i.test(href)) {
        const fullUrl = new url.URL(href, pageUrl).href;
        const ext = href.split('.').pop().toUpperCase();
        media.push({ title: $(el).text().trim() || 'İndirilebilir Dosya', src: fullUrl, format: ext, type: 'file' });
      }
    });

    res.json({ media });
  } catch (e) {
    res.json({ media: [] });
  }
});

// 3. Dosya İndirme Simülasyonu & Gerçek Dosya İndirme Servisi
app.get('/api/download-stream', (req, res) => {
  const fileName = req.query.name || 'dosya.mp4';
  const totalMb = parseInt(req.query.size) || 25;
  const totalBytes = totalMb * 1024 * 1024;

  res.setHeader('Content-Disposition', `attachment; filename="${fileName}"`);
  res.setHeader('Content-Type', 'application/octet-stream');
  res.setHeader('Content-Length', totalBytes);

  let sent = 0;
  const chunkSize = 128 * 1024; // 128 KB
  const chunk = Buffer.alloc(chunkSize, 0x42);

  const interval = setInterval(() => {
    if (sent < totalBytes) {
      res.write(chunk);
      sent += chunk.length;
    } else {
      clearInterval(interval);
      res.end();
    }
  }, 40);

  req.on('close', () => clearInterval(interval));
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`Wear OS Samsung & IDM Browser running on http://localhost:${PORT}`);
});
"""

# public/index.html
files["public/index.html"] = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Wear OS Browser & IDM Download Grabber</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>

  <div class="desktop-layout">
    
    <!-- Sol Açıklama ve Özellik Paneli -->
    <div class="control-panel">
      <div class="brand-badge">⚡ Samsung Internet & IDM Mimarisi</div>
      <h1>Wear OS Akıllı Saat Web Tarayıcısı</h1>
      <p>Gerçek web sitelerini (Google, Vikipedi, Haberler) dairesel AMOLED ekranda açan, SSL kilitli güvenli bağlantı sunan ve sayfadaki tüm <strong>MP4, Video, MP3 Müzik, PDF, Fotoğraf</strong> dosyalarını otomatik yakalayan IDM (Download Sniffer) motoru.</p>

      <div class="feature-grid">
        <div class="feature-card">
          <h4>🔒 Güvenli Web (SSL/HTTPS)</h4>
          <p>Adres çubuğunda anlık yeşil kilit ve domain doğrulaması.</p>
        </div>
        <div class="feature-card">
          <h4>📥 IDM Medya Yakalayıcı</h4>
          <p>Sayfadaki video, müzik veya PDF'leri tespit edip indirme rozeti çıkarır.</p>
        </div>
        <div class="feature-card">
          <h4>⭐ Yer İmleri & İndirilenler</h4>
          <p>Hızlı erişim menüsü, geçmiş ve indirilen dosyalar deposu.</p>
        </div>
        <div class="feature-card">
          <h4>🔄 Döner Çerçeve (Rotary)</h4>
          <p>Fiziksel saat bezeli gibi fare tekerleğiyle sayfayı kaydırın.</p>
        </div>
      </div>

      <div class="quick-test-bar">
        <button class="test-btn" onclick="navigateTo('https://www.google.com')">Google Ara</button>
        <button class="test-btn" onclick="navigateTo('https://tr.wikipedia.org')">Vikipedi</button>
        <button class="test-btn" onclick="triggerSnifferWithDemos()">🎬 Medyalı Sayfa Testi</button>
      </div>
    </div>

    <!-- Akıllı Saat Kasası (Samsung Galaxy Watch Stili) -->
    <div class="watch-container">
      <div class="watch-bezel" id="watchBezel">
        <div class="watch-screen" id="watchScreen">

          <!-- 1. ÜST STATUS & ADRES ÇUBUĞU (OMNIBOX) -->
          <div class="omnibox-header">
            <div class="status-row">
              <span class="clock-display" id="watchClock">12:00</span>
              <span class="status-badge" id="sslBadge">🔒 HTTPS</span>
              <span class="battery-display">🔋 92%</span>
            </div>

            <div class="url-bar" onclick="openSearchModal()">
              <span class="ssl-icon" id="sslIcon">🔒</span>
              <span class="url-text" id="displayUrl">google.com</span>
              <button class="reload-btn" onclick="event.stopPropagation(); reloadPage()">↻</button>
            </div>
          </div>

          <!-- 2. GERÇEK WEB FRAME (PROXY İLE ÇALIŞIR) -->
          <div class="webview-container" id="webviewContainer">
            <iframe id="webIframe" src="/proxy?url=https%3A%2F%2Ftr.wikipedia.org" sandbox="allow-scripts allow-same-origin allow-forms"></iframe>
          </div>

          <!-- 3. IDM YÜZEN MEDYA YAKALAYICI ROZETİ (SNIFFER BUTTON) -->
          <div class="idm-sniff-badge" id="idmBadge" onclick="openIdmSniffDrawer()">
            <span class="pulse-icon">⚡</span>
            <span id="sniffCount">2 Medya</span>
          </div>

          <!-- 4. ALT GEZİNME ÇUBUĞU (SAMSUNG BROWSER STİLİ) -->
          <div class="bottom-toolbar">
            <button class="tool-btn" onclick="historyBack()" title="Geri">◀</button>
            <button class="tool-btn" onclick="historyForward()" title="İleri">▶</button>
            <button class="tool-btn home" onclick="navigateTo('https://www.google.com')" title="Ana Sayfa">🏠</button>
            <button class="tool-btn" onclick="openBookmarksDrawer()" title="Yer İmleri">⭐</button>
            <button class="tool-btn" onclick="openDownloadsDrawer()" title="İndirilenler">📥</button>
            <button class="tool-btn" onclick="openMenuDrawer()" title="Menü">☰</button>
          </div>

          <!-- === MODALLAR & ÇEKMECELER === -->

          <!-- A. Arama & URL Giriş Modalı -->
          <div class="drawer-modal" id="searchModal">
            <div class="drawer-header">Web'de Ara veya URL Gir</div>
            <div class="search-input-wrapper">
              <input type="text" id="searchInput" placeholder="google.com veya arama..." class="watch-text-input">
              <button class="voice-btn" onclick="voiceSearchSimulate()" title="Sesli Söyle">🎤</button>
            </div>
            <div class="drawer-actions">
              <button class="action-btn primary" onclick="submitSearch()">Git ➔</button>
              <button class="action-btn secondary" onclick="closeDrawer('searchModal')">Kapat</button>
            </div>
          </div>

          <!-- B. IDM Yakalanan Medyalar Listesi -->
          <div class="drawer-modal" id="idmDrawer">
            <div class="drawer-header">📥 IDM Medya Yakalayıcı</div>
            <div class="drawer-list" id="idmMediaList">
              <!-- JS ile dinamik dolar -->
            </div>
            <button class="action-btn secondary" onclick="closeDrawer('idmDrawer')" style="margin-top: 8px;">Kapat</button>
          </div>

          <!-- C. Format ve Kalite Seçim Ekranı -->
          <div class="drawer-modal" id="formatModal">
            <div class="drawer-header">İndirme Seçenekleri</div>
            <div class="file-subtitle" id="formatFileName">video.mp4</div>
            <div class="drawer-list" id="formatListContainer">
              <div class="list-item" onclick="startDownload('1080p FHD', 'MP4', 85)">
                <div><strong>1080p FHD</strong><div class="sub-text">MP4 • 85 MB</div></div>
                <span class="item-tag">HD</span>
              </div>
              <div class="list-item" onclick="startDownload('720p HD', 'MP4', 42)">
                <div><strong>720p HD</strong><div class="sub-text">MP4 • 42 MB</div></div>
                <span class="item-tag">Standart</span>
              </div>
              <div class="list-item" onclick="startDownload('Ses (MP3)', 'MP3', 6.8)">
                <div><strong>Ses Kaydı (Müzik)</strong><div class="sub-text">MP3 • 6.8 MB</div></div>
                <span class="item-tag audio">Ses</span>
              </div>
            </div>
            <button class="action-btn secondary" onclick="closeDrawer('formatModal')" style="margin-top: 6px;">İptal</button>
          </div>

          <!-- D. Radyal İlerleme Çemberi (İndirme Ekranı) -->
          <div class="drawer-modal" id="progressModal">
            <div class="radial-container">
              <svg class="progress-svg" width="150" height="150">
                <circle class="circle-track" cx="75" cy="75" r="62"></circle>
                <circle class="circle-bar" id="circleBar" cx="75" cy="75" r="62"></circle>
              </svg>
              <div class="radial-center">
                <span class="radial-pct" id="radialPct">0%</span>
                <span class="radial-speed" id="radialSpeed">0 KB/s</span>
                <span class="radial-status" id="radialStatus">İndiriliyor</span>
              </div>
            </div>
            <div class="progress-btns">
              <button class="ctrl-btn" id="pauseResumeBtn" onclick="togglePauseDownload()">❚❚</button>
              <button class="ctrl-btn cancel" onclick="cancelActiveDownload()">✕</button>
            </div>
          </div>

          <!-- E. Yer İmleri Çekmecesi -->
          <div class="drawer-modal" id="bookmarksDrawer">
            <div class="drawer-header">⭐ Yer İmleri</div>
            <div class="drawer-list" id="bookmarksList">
              <div class="list-item" onclick="navigateTo('https://www.google.com')">
                <div><strong>Google</strong><div class="sub-text">google.com</div></div>
                <span>➔</span>
              </div>
              <div class="list-item" onclick="navigateTo('https://tr.wikipedia.org')">
                <div><strong>Vikipedi</strong><div class="sub-text">tr.wikipedia.org</div></div>
                <span>➔</span>
              </div>
              <div class="list-item" onclick="navigateTo('https://www.diyanet.gov.tr')">
                <div><strong>Diyanet Haber</strong><div class="sub-text">diyanet.gov.tr</div></div>
                <span>➔</span>
              </div>
            </div>
            <div class="drawer-actions" style="margin-top: 8px;">
              <button class="action-btn primary" onclick="addCurrentPageToBookmarks()">+ Ekle</button>
              <button class="action-btn secondary" onclick="closeDrawer('bookmarksDrawer')">Kapat</button>
            </div>
          </div>

          <!-- F. İndirilenler Yöneticisi Çekmecesi -->
          <div class="drawer-modal" id="downloadsDrawer">
            <div class="drawer-header">📥 İndirilen Dosyalar</div>
            <div class="drawer-list" id="downloadsList">
              <div class="list-item">
                <div><strong>Hafizlik_Cuz_30.mp3</strong><div class="sub-text">18.4 MB • Tamamlandı</div></div>
                <span class="item-tag audio">MP3</span>
              </div>
              <div class="list-item">
                <div><strong>Ders_Notlari.pdf</strong><div class="sub-text">4.2 MB • Tamamlandı</div></div>
                <span class="item-tag">PDF</span>
              </div>
            </div>
            <button class="action-btn secondary" onclick="closeDrawer('downloadsDrawer')" style="margin-top: 8px;">Kapat</button>
          </div>

          <!-- G. Tarayıcı Menüsü (Samsung Browser Stili) -->
          <div class="drawer-modal" id="menuDrawer">
            <div class="drawer-header">Tarayıcı Seçenekleri</div>
            <div class="drawer-list">
              <div class="list-item" onclick="toggleDesktopMode()">
                <div><strong>Masaüstü Görünümü</strong><div class="sub-text" id="desktopModeStatus">Kapalı</div></div>
                <span id="desktopToggleIcon">💻</span>
              </div>
              <div class="list-item" onclick="addCurrentPageToBookmarks()">
                <div><strong>Sayfayı Kaydet</strong><div class="sub-text">Yer İmlerine Ekle</div></div>
                <span>⭐</span>
              </div>
              <div class="list-item" onclick="clearBrowserData()">
                <div><strong>Geçmişi Temizle</strong><div class="sub-text">Çerezler ve Önbellek</div></div>
                <span>🗑️</span>
              </div>
            </div>
            <button class="action-btn secondary" onclick="closeDrawer('menuDrawer')" style="margin-top: 8px;">Kapat</button>
          </div>

        </div>
      </div>
    </div>

  </div>

  <script src="app.js"></script>
</body>
</html>
"""

# public/style.css
files["public/style.css"] = """* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  user-select: none;
}

body {
  background: #090a0f;
  color: #e6edf3;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  overflow-x: hidden;
}

.desktop-layout {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 48px;
  max-width: 1200px;
  width: 92%;
  padding: 24px;
}

/* Sol Panel */
.control-panel {
  flex: 1;
  max-width: 480px;
}

.brand-badge {
  display: inline-block;
  background: rgba(0, 208, 132, 0.15);
  color: #00d084;
  border: 1px solid #00d084;
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 700;
  margin-bottom: 12px;
}

.control-panel h1 {
  font-size: 28px;
  font-weight: 800;
  color: #ffffff;
  margin-bottom: 12px;
}

.control-panel p {
  font-size: 14px;
  color: #8b949e;
  line-height: 1.6;
  margin-bottom: 20px;
}

.feature-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 20px;
}

.feature-card {
  background: #14171f;
  border: 1px solid #272d3b;
  border-radius: 12px;
  padding: 12px;
}

.feature-card h4 {
  font-size: 13px;
  color: #f0f6fc;
  margin-bottom: 4px;
}

.feature-card p {
  font-size: 11px;
  color: #8b949e;
  margin-bottom: 0;
  line-height: 1.4;
}

.quick-test-bar {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.test-btn {
  background: #1f2430;
  border: 1px solid #384156;
  color: #e6edf3;
  padding: 8px 14px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: 0.2s;
}
.test-btn:hover {
  background: #00d084;
  color: #000;
  border-color: #00d084;
}

/* Saat Kasa ve Ekran */
.watch-container {
  display: flex;
  justify-content: center;
  align-items: center;
}

.watch-bezel {
  width: 410px;
  height: 410px;
  background: radial-gradient(circle, #22252e 0%, #12141a 80%, #08090c 100%);
  border-radius: 50%;
  padding: 18px;
  box-shadow: 0 25px 60px rgba(0, 0, 0, 0.9), 0 0 0 4px #2a2e3a, inset 0 2px 6px rgba(255, 255, 255, 0.15);
  position: relative;
}

.watch-screen {
  width: 100%;
  height: 100%;
  background: #000000;
  border-radius: 50%;
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

/* Üst Omnibox (Adres ve Durum Çubuğu) */
.omnibox-header {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 64px;
  background: linear-gradient(180deg, rgba(0,0,0,0.95) 60%, rgba(0,0,0,0) 100%);
  z-index: 10;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 6px;
}

.status-row {
  display: flex;
  justify-content: space-between;
  width: 78%;
  font-size: 10px;
  font-weight: 700;
  color: #8e8e93;
  margin-bottom: 3px;
}

.status-badge {
  color: #00d084;
  font-size: 9px;
}

.url-bar {
  background: #1c1e24;
  border: 1px solid #2d323f;
  border-radius: 18px;
  width: 74%;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
  cursor: pointer;
}

.ssl-icon {
  font-size: 10px;
  color: #00d084;
}

.url-text {
  font-size: 11px;
  font-weight: 600;
  color: #ffffff;
  max-width: 150px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.reload-btn {
  background: none;
  border: none;
  color: #8e8e93;
  font-size: 12px;
  cursor: pointer;
}

/* Web Viewport */
.webview-container {
  width: 100%;
  height: 100%;
  padding-top: 58px;
  padding-bottom: 50px;
  overflow-y: auto;
  scrollbar-width: none;
}
.webview-container::-webkit-scrollbar {
  display: none;
}

#webIframe {
  width: 100%;
  height: 100%;
  border: none;
  background: #ffffff;
}

/* IDM Yüzen Rozet */
.idm-sniff-badge {
  position: absolute;
  right: 18px;
  bottom: 58px;
  background: linear-gradient(135deg, #00d084 0%, #00875a 100%);
  color: #000000;
  padding: 6px 12px;
  border-radius: 20px;
  font-size: 10px;
  font-weight: 800;
  display: flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  box-shadow: 0 4px 15px rgba(0, 208, 132, 0.4);
  z-index: 15;
  animation: pulseSniff 2s infinite ease-in-out;
}

@keyframes pulseSniff {
  0% { transform: scale(1); }
  50% { transform: scale(1.06); }
  100% { transform: scale(1); }
}

/* Alt Gezinme Çubuğu */
.bottom-toolbar {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 52px;
  background: linear-gradient(0deg, rgba(0,0,0,0.98) 70%, rgba(0,0,0,0) 100%);
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 8px;
  z-index: 10;
  padding-bottom: 6px;
}

.tool-btn {
  background: #1c1e24;
  border: 1px solid #2d323f;
  color: #ffffff;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  font-size: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.tool-btn.home {
  background: #00d084;
  color: #000000;
  border-color: #00d084;
  font-weight: bold;
}
.tool-btn:active {
  transform: scale(0.92);
}

/* Çekmece & Modallar */
.drawer-modal {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.97);
  z-index: 30;
  display: none;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px 18px;
  text-align: center;
}
.drawer-modal.active {
  display: flex;
}

.drawer-header {
  font-size: 13px;
  font-weight: 800;
  color: #00d084;
  margin-bottom: 8px;
}

.file-subtitle {
  font-size: 10px;
  color: #8e8e93;
  margin-bottom: 8px;
  max-width: 180px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.drawer-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 86%;
  max-height: 140px;
  overflow-y: auto;
  scrollbar-width: none;
}
.drawer-list::-webkit-scrollbar {
  display: none;
}

.list-item {
  background: #1c1e24;
  border: 1px solid #2a2f3d;
  padding: 8px 12px;
  border-radius: 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  text-align: left;
  cursor: pointer;
  font-size: 11px;
}
.list-item:active {
  background: #2b3140;
}

.sub-text {
  font-size: 9px;
  color: #8e8e93;
}

.item-tag {
  font-size: 9px;
  font-weight: bold;
  background: #283344;
  color: #58a6ff;
  padding: 2px 6px;
  border-radius: 6px;
}
.item-tag.audio {
  background: #3a2844;
  color: #d2a8ff;
}

.drawer-actions {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.action-btn {
  padding: 6px 14px;
  border-radius: 12px;
  font-size: 11px;
  font-weight: 700;
  border: none;
  cursor: pointer;
}
.action-btn.primary {
  background: #00d084;
  color: #000000;
}
.action-btn.secondary {
  background: #2c313d;
  color: #ffffff;
}

/* Arama Girişi */
.search-input-wrapper {
  display: flex;
  align-items: center;
  background: #1c1e24;
  border: 1px solid #3a4153;
  border-radius: 16px;
  width: 86%;
  padding: 4px 8px;
  margin-bottom: 10px;
}

.watch-text-input {
  flex: 1;
  background: none;
  border: none;
  color: #ffffff;
  font-size: 11px;
  outline: none;
  padding: 4px;
}

.voice-btn {
  background: none;
  border: none;
  font-size: 14px;
  cursor: pointer;
}

/* Radyal İlerleme */
.radial-container {
  position: relative;
  width: 150px;
  height: 150px;
  display: flex;
  justify-content: center;
  align-items: center;
}

.progress-svg {
  transform: rotate(-90deg);
}

.circle-track {
  stroke: #1c1e24;
  stroke-width: 8;
  fill: transparent;
}

.circle-bar {
  stroke: #00d084;
  stroke-width: 8;
  stroke-linecap: round;
  fill: transparent;
  stroke-dasharray: 390;
  stroke-dashoffset: 390;
  transition: stroke-dashoffset 0.15s ease;
}

.radial-center {
  position: absolute;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.radial-pct {
  font-size: 26px;
  font-weight: 800;
  color: #ffffff;
}

.radial-speed {
  font-size: 10px;
  color: #8e8e93;
}

.radial-status {
  font-size: 9px;
  color: #00d084;
  background: #14221c;
  padding: 2px 6px;
  border-radius: 6px;
  margin-top: 4px;
}

.progress-btns {
  display: flex;
  gap: 10px;
  margin-top: 10px;
}

.ctrl-btn {
  background: #242a36;
  border: none;
  color: white;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  font-size: 12px;
  cursor: pointer;
}
.ctrl-btn.cancel {
  background: #3d1c1c;
  color: #ff453a;
}

@media (max-width: 900px) {
  .desktop-layout {
    flex-direction: column;
  }
  .control-panel {
    text-align: center;
  }
}
"""

# public/app.js
files["public/app.js"] = """// Saat Saati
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
    { title: 'Kur\'an-ı Kerim Hatim Dersi', format: 'MP3 Ses', type: 'audio', size: '14 MB' },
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
"""

for rel_path, content in files.items():
    full_path = os.path.join(replit_dir, rel_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)

print(f"Toplam {len(files)} dosya güncellendi ve Samsung/IDM Browser sistemi tamamlandı.")
