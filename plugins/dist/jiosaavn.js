/**
 * JioSaavn 插件（MusicFree 协议）
 * 音源：JioSaavn（印度最大音乐平台，覆盖大量欧美/国际曲库）
 * 特点：无需登录、无风控、直连 CDN、支持 12k~320kbps
 *
 * 关键：返回的 encrypted_media_url 用 DES/ECB 解密后得到真实 CDN 地址，
 * 把 _96 换成 _320 就是 320kbps 版本。
 */
'use strict';

const CryptoJS = require('crypto-js');

const API = 'https://www.jiosaavn.com/api.php';
const UA =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36';

const QUALITY_SUFFIX = {
  low: '_12',
  standard: '_96',
  high: '_160',
  super: '_320',
};

function buildUrl(endpoint, params) {
  const u = new URL(API);
  u.searchParams.append('__call', endpoint);
  u.searchParams.append('_format', 'json');
  u.searchParams.append('_marker', '0');
  u.searchParams.append('api_version', '4');
  u.searchParams.append('ctx', 'web6dot0');
  for (const k of Object.keys(params || {})) {
    const v = params[k];
    if (v === undefined || v === null || v === '') continue;
    u.searchParams.append(k, String(v));
  }
  return u.toString();
}

function decryptMedia(enc) {
  try {
    const key = CryptoJS.enc.Utf8.parse('38346591');
    const iv = CryptoJS.enc.Utf8.parse('00000000');
    const out = CryptoJS.DES.decrypt(enc, key, {
      iv,
      mode: CryptoJS.mode.ECB,
      padding: CryptoJS.pad.Pkcs7,
    }).toString(CryptoJS.enc.Utf8);
    return out || null;
  } catch (e) {
    return null;
  }
}

function pick(obj, keys) {
  for (const k of keys) {
    if (obj && obj[k] !== undefined && obj[k] !== null && obj[k] !== '') return obj[k];
  }
  return '';
}

function decodeEntities(s) {
  if (!s) return '';
  return String(s)
    .replace(/&quot;/g, '"')
    .replace(/&#039;/g, "'")
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>');
}

function imageOf(link, size) {
  if (!link) return undefined;
  return String(link)
    .replace(/150x150|50x50/, size || '500x500')
    .replace(/^http:\/\//, 'https://');
}

/** 把 JioSaavn 的 song 对象转成 MusicFree 的 musicItem */
function toMusicItem(raw) {
  const mi = raw.more_info || {};
  const enc = pick(mi, ['encrypted_media_url', 'encrypted_media_path']);
  const plain = enc ? decryptMedia(enc) : null;
  const id = pick(raw, ['id']) || enc;
  const artists = mi.music || '';
  return {
    id: id,
    title: decodeEntities(pick(raw, ['song', 'title'])),
    artist: decodeEntities(artists),
    artwork: imageOf(pick(raw, ['image']), '500x500'),
    album: decodeEntities(pick(mi, ['album'])),
    duration: Number(pick(mi, ['duration'])) || 0,
    // 私有字段：加密串，getMediaSource 靠它出直链
    _enc: enc || '',
    _plain: plain || '',
    _perma: pick(raw, ['perma_url']),
  };
}

function toAlbumItem(raw) {
  const mi = raw.more_info || {};
  return {
    id: pick(raw, ['albumid', 'id']),
    title: decodeEntities(pick(raw, ['title', 'name'])),
    artist: decodeEntities(pick(mi, ['music', 'artistName'])),
    artwork: imageOf(pick(raw, ['image']), '500x500'),
    date: pick(raw, ['year']),
    description: '',
    _perma: pick(raw, ['perma_url']),
  };
}

function toArtistItem(raw) {
  return {
    id: pick(raw, ['artistId', 'id']),
    name: decodeEntities(pick(raw, ['name', 'title'])),
    avatar: imageOf(pick(raw, ['image']), '500x500'),
    _perma: pick(raw, ['perma_url']),
  };
}

function toSheetItem(raw) {
  const mi = raw.more_info || {};
  return {
    id: pick(raw, ['listid', 'id']),
    title: decodeEntities(pick(raw, ['title', 'listname'])),
    artist: decodeEntities(pick(mi, ['firstname', 'music'])),
    artwork: imageOf(pick(raw, ['image']), '500x500'),
    description: '',
    _count: pick(raw, ['list_count', 'song_count']),
    _perma: pick(raw, ['perma_url']),
  };
}

module.exports = {
  platform: 'JioSaavn',
  version: '1.0.0',
  author: 'MJ',
  srcUrl: 'https://www.jiosaavn.com',
  cacheControl: 'no-cache',
  primaryKey: ['id'],
  supportedSearchType: ['music', 'album', 'artist', 'sheet'],
  defaultSearchType: 'music',

  async search(query, page, type) {
    page = page || 1;
    const n = 20;

    if (type === 'album') {
      const u = buildUrl('search.getAlbumResults', { q: query, p: page, n });
      const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
      const j = typeof r === 'string' ? JSON.parse(r) : r;
      return { isEnd: true, data: (j.results || []).map(toAlbumItem) };
    }

    if (type === 'artist') {
      const u = buildUrl('search.getArtistResults', { q: query, p: page, n });
      const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
      const j = typeof r === 'string' ? JSON.parse(r) : r;
      return { isEnd: true, data: (j.results || []).map(toArtistItem) };
    }

    if (type === 'sheet') {
      const u = buildUrl('search.getPlaylistResults', { q: query, p: page, n });
      const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
      const j = typeof r === 'string' ? JSON.parse(r) : r;
      return { isEnd: true, data: (j.results || []).map(toSheetItem) };
    }

    const u = buildUrl('search.getResults', { q: query, p: page, n });
    const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
    const j = typeof r === 'string' ? JSON.parse(r) : r;
    const list = (j.results || []).map(toMusicItem).filter((x) => x.id);
    return { isEnd: list.length < n, data: list };
  },

  async getMediaSource(musicItem, quality) {
    quality = quality || 'standard';
    const suffix = QUALITY_SUFFIX[quality] || '_320';

    let plain = musicItem._plain;
    if (!plain && musicItem._enc) plain = decryptMedia(musicItem._enc);

    // 兜底：按 id 现查
    if (!plain && musicItem.id) {
      const u = buildUrl('song.getDetails', { pids: musicItem.id });
      const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
      const j = typeof r === 'string' ? JSON.parse(r) : r;
      const first = j && j[Object.keys(j)[0]];
      const enc = first && first.more_info && first.more_info.encrypted_media_url;
      if (enc) plain = decryptMedia(enc);
    }

    if (!plain) {
      throw new Error('无法取得播放地址（该曲目可能无版权或已下架）');
    }

    // 已是高码率就原样返回；否则换后缀（JioSaavn 直链后缀可自由替换）
    let url = plain;
    if (/_96|_160|_320|_48|_12/.test(plain)) {
      url = plain.replace(/_(12|48|96|160|320)\./, suffix + '.');
    }

    return {
      url,
      quality: quality,
      headers: { 'User-Agent': UA },
    };
  },

  async getAlbumInfo(albumItem, page) {
    const id = albumItem && albumItem.id;
    if (!id) throw new Error('缺少 album id');
    const u = buildUrl('content.getAlbumDetails', { albumid: id });
    const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
    const j = typeof r === 'string' ? JSON.parse(r) : r;
    const songs = (j.songs || []).map(toMusicItem).filter((x) => x.id);
    return {
      isEnd: true,
      albumItem: albumItem,
      musicList: songs,
    };
  },

  async getArtistWorks(artistItem, page, type) {
    const id = artistItem && artistItem.id;
    if (!id) throw new Error('缺少 artist id');
    const u = buildUrl('artist.getArtistMoreSong', {
      artistId: id,
      page: page || 1,
      n_song: 20,
      n_album: 10,
    });
    const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
    const j = typeof r === 'string' ? JSON.parse(r) : r;
    const songs = (j.topSongs || j.songs || []).map(toMusicItem).filter((x) => x.id);
    return { isEnd: songs.length < 20, musicList: songs };
  },

  async getSheetInfo(sheetItem) {
    const id = sheetItem && sheetItem.id;
    if (!id) throw new Error('缺少 playlist id');
    const u = buildUrl('playlist.getDetails', { listid: id });
    const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
    const j = typeof r === 'string' ? JSON.parse(r) : r;
    const songs = (j.songs || []).map(toMusicItem).filter((x) => x.id);
    return { isEnd: true, sheetItem: sheetItem, musicList: songs };
  },

  async getTopLists() {
    const u = buildUrl('content.getTrending', {});
    const r = await env.request(u, { headers: { 'User-Agent': UA }, responseType: 'json' });
    const j = typeof r === 'string' ? JSON.parse(r) : r;
    const songs = (Array.isArray(j) ? j : j.data || []).map(toMusicItem).filter((x) => x.id);
    return [
      {
        title: 'JioSaavn 热门',
        data: [{ id: 'trending', title: 'Trending Now', _songs: songs }],
      },
    ];
  },
};
