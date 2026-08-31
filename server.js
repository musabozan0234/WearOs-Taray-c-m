const express = require('express');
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
              if (/\\.(mp4|mp3|pdf|zip|apk|webm|mkv|wav|jpg|png|flac)(\\?.*)?$/i.test(h)) {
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
      if (href && /\.(mp4|mp3|pdf|zip|apk|jpg|png)$/i.test(href)) {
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
