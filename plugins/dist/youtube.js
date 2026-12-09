/**
 * YouTube 插件（MusicFree 协议，走自建 yt-dlp 后端）
 *
 * 为什么需要后端：Invidious 从 2024 起被 YouTube 封了取流，
 * 客户端直连 `adaptiveFormats` 会拿到空数组、`latest_version` 返回 HTML。
 * 这里把解流交给服务器上的 yt-dlp（天然带正确签名），插件只调 HTTP。
 *
 * 后端：http://38.92.9.209/mj/yt
 *   GET /search?q=&limit=      -> { count, data:[{id,title,artist,duration,artwork}] }
 *   GET /stream?id=&quality=   -> 直接回音频流（支持 Range）
 *   GET /info?id=&quality=     -> { id, url, quality }
 */
'use strict';

const BACKEND = 'http://38.92.9.209/mj/yt';
const UA =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1';

async function getJSON(url, timeoutMs) {
  const r = await env.request(url, {
    headers: { 'User-Agent': UA, Accept: 'application/json' },
    responseType: 'json',
    timeout: timeoutMs || 30000,
  });
  if (typeof r === 'string') {
    try { return JSON.parse(r); } catch (e) { return null; }
  }
  return r;
}

function toMusicItem(v) {
  return {
    id: String(v.id || ''),
    title: v.title || '',
    artist: v.artist || '',
    artwork: v.artwork || ('https://i.ytimg.com/vi/' + v.id + '/hqdefault.jpg'),
    album: 'YouTube',
    duration: Number(v.duration) || 0,
  };
}

module.exports = {
  platform: 'YouTube',
  version: '2.0.0',
  author: 'MJ',
  srcUrl: 'https://www.youtube.com',
  cacheControl: 'no-cache',
  primaryKey: ['id'],
  supportedSearchType: ['music'],
  defaultSearchType: 'music',

  async search(query, page, type) {
    page = page || 1;
    const limit = 20;
    const url = BACKEND + '/search?q=' + encodeURIComponent(query) + '&limit=' + (limit * page);
    const d = await getJSON(url, 45000);
    if (!d || !Array.isArray(d.data)) {
      throw new Error('YouTube 后端不可达：' + BACKEND);
    }
    const start = (page - 1) * limit;
    const list = d.data.slice(start, start + limit).map(toMusicItem).filter((x) => x.id);
    return { isEnd: list.length < limit, data: list };
  },

  async getMediaSource(musicItem, quality) {
    const id = musicItem && musicItem.id;
    if (!id) throw new Error('缺少 videoId');

    // quality 映射到后端档位
    const q = {
      low: 'low',
      standard: 'standard',
      high: 'high',
      super: 'super',
    }[quality] || 'super';

    // 直接给后端的 /stream（服务端代转，支持 Range，iOS 拖动进度条没问题）
    const url = BACKEND + '/stream?id=' + encodeURIComponent(id) + '&quality=' + q;
    return {
      url,
      quality: quality,
      headers: { 'User-Agent': UA },
    };
  },

  async getMusicInfo(musicItem) {
    return musicItem;
  },
};
