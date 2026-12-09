/**
 * YouTube 插件 v2.1.0（MusicFree 协议，走自建 yt-dlp 后端）
 *
 * 兼容性要点（Sonnets 的 JavaScriptCore 环境）：
 *   - 没有 URL / URLSearchParams
 *   - env 上没有 request 方法，只能用标准 fetch
 */
'use strict';

const BACKEND = 'http://38.92.9.209/mj/yt';
const UA =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1';

async function getJson(url) {
  const res = await fetch(url, {
    method: 'GET',
    headers: { 'User-Agent': UA, Accept: 'application/json' },
  });
  const text = await res.text();
  if (!text) throw new Error('YouTube 后端无响应（HTTP ' + res.status + '）');
  try {
    return JSON.parse(text);
  } catch (e) {
    throw new Error('YouTube 后端返回非 JSON（HTTP ' + res.status + '）：' + String(text).slice(0, 80));
  }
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
  version: '2.1.0',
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
    const d = await getJson(url);
    if (!d || !Array.isArray(d.data)) {
      throw new Error('YouTube 后端返回格式异常');
    }
    const start = (page - 1) * limit;
    const list = d.data.slice(start, start + limit).map(toMusicItem).filter(function (x) { return x.id; });
    return { isEnd: list.length < limit, data: list };
  },

  async getMediaSource(musicItem, quality) {
    const id = musicItem && musicItem.id;
    if (!id) throw new Error('缺少 videoId');
    const q = ({ low: 'low', standard: 'standard', high: 'high', super: 'super' })[quality] || 'super';
    return {
      url: BACKEND + '/stream?id=' + encodeURIComponent(id) + '&quality=' + q,
      quality: quality,
      headers: { 'User-Agent': UA },
    };
  },

  async getMusicInfo(musicItem) {
    return musicItem;
  },
};
