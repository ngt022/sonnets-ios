/**
 * JioSaavn 插件 v1.1.0（MusicFree 协议）
 *
 * 修复：Sonnets 的 JavaScriptCore 没有 URL / URLSearchParams，
 *       原来的 new URL() 会抛 "buildUrl 执行失败"。
 *       改成纯字符串拼接。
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

/** 纯字符串拼 URL，不依赖 URL/URLSearchParams */
function buildUrl(endpoint, params) {
  let qs = '__call=' + encodeURIComponent(endpoint) +
    '&_format=json&_marker=0&api_version=4&ctx=web6dot0';
  if (params) {
    for (const k in params) {
      if (!Object.prototype.hasOwnProperty.call(params, k)) continue;
      const v = params[k];
      if (v === undefined || v === null || v === '') continue;
      qs += '&' + encodeURIComponent(k) + '=' + encodeURIComponent(String(v));
    }
  }
  return API + '?' + qs;
}

function decryptMedia(enc) {
  try {
    const key = CryptoJS.enc.Utf8.parse('38346591');
    const iv = CryptoJS.enc.Utf8.parse('00000000');
    const out = CryptoJS.DES.decrypt(enc, key, {
      iv: iv,
      mode: CryptoJS.mode.ECB,
      padding: CryptoJS.pad.Pkcs7,
    }).toString(CryptoJS.enc.Utf8);
    return out || null;
  } catch (e) {
    return null;
  }
}

function pick(obj, keys) {
  for (let i = 0; i < keys.length; i++) {
    const k = keys[i];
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

function toMusicItem(raw) {
  const mi = raw.more_info || {};
  const enc = pick(mi, ['encrypted_media_url', 'encrypted_media_path']);
  const plain = enc ? decryptMedia(enc) : null;
  return {
    id: pick(raw, ['id']) || enc,
    title: decodeEntities(pick(raw, ['song', 'title'])),
    artist: decodeEntities(pick(mi, ['music'])),
    artwork: imageOf(pick(raw, ['image']), '500x500'),
    album: decodeEntities(pick(mi, ['album'])),
    duration: Number(pick(mi, ['duration'])) || 0,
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
  };
}

function toArtistItem(raw) {
  return {
    id: pick(raw, ['artistId', 'id']),
    name: decodeEntities(pick(raw, ['name', 'title'])),
    avatar: imageOf(pick(raw, ['image']), '500x500'),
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
  };
}

function asJson(r) {
  if (typeof r === 'string') {
    try { return JSON.parse(r); } catch (e) { return null; }
  }
  return r;
}

const HDRS = { 'User-Agent': UA, Accept: 'application/json' };

module.exports = {
  platform: 'JioSaavn',
  version: '1.1.0',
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
      const j = asJson(await env.request(buildUrl('search.getAlbumResults', { q: query, p: page, n: n }), { headers: HDRS, responseType: 'json' }));
      return { isEnd: true, data: ((j && j.results) || []).map(toAlbumItem) };
    }
    if (type === 'artist') {
      const j = asJson(await env.request(buildUrl('search.getArtistResults', { q: query, p: page, n: n }), { headers: HDRS, responseType: 'json' }));
      return { isEnd: true, data: ((j && j.results) || []).map(toArtistItem) };
    }
    if (type === 'sheet') {
      const j = asJson(await env.request(buildUrl('search.getPlaylistResults', { q: query, p: page, n: n }), { headers: HDRS, responseType: 'json' }));
      return { isEnd: true, data: ((j && j.results) || []).map(toSheetItem) };
    }

    const j = asJson(await env.request(buildUrl('search.getResults', { q: query, p: page, n: n }), { headers: HDRS, responseType: 'json' }));
    if (!j) throw new Error('JioSaavn 返回内容无法解析');
    const list = ((j.results) || []).map(toMusicItem).filter(function (x) { return x.id; });
    return { isEnd: list.length < n, data: list };
  },

  async getMediaSource(musicItem, quality) {
    quality = quality || 'standard';
    const suffix = QUALITY_SUFFIX[quality] || '_320';

    let plain = musicItem._plain;
    if (!plain && musicItem._enc) plain = decryptMedia(musicItem._enc);

    if (!plain && musicItem.id) {
      const j = asJson(await env.request(
        buildUrl('song.getDetails', { pids: musicItem.id }), { headers: HDRS, responseType: 'json' }));
      if (j) {
        const keys = Object.keys(j);
        const first = keys.length ? j[keys[0]] : null;
        const enc = first && first.more_info && first.more_info.encrypted_media_url;
        if (enc) plain = decryptMedia(enc);
      }
    }

    if (!plain) throw new Error('无法取得播放地址（该曲目可能无版权或已下架）');

    let url = plain;
    if (/_(12|48|96|160|320)\./.test(plain)) {
      url = plain.replace(/_(12|48|96|160|320)\./, suffix + '.');
    }

    return { url: url, quality: quality, headers: { 'User-Agent': UA } };
  },

  async getAlbumInfo(albumItem, page) {
    const id = albumItem && albumItem.id;
    if (!id) throw new Error('缺少 album id');
    const j = asJson(await env.request(
      buildUrl('content.getAlbumDetails', { albumid: id }), { headers: HDRS, responseType: 'json' }));
    const songs = ((j && j.songs) || []).map(toMusicItem).filter(function (x) { return x.id; });
    return { isEnd: true, albumItem: albumItem, musicList: songs };
  },

  async getArtistWorks(artistItem, page, type) {
    const id = artistItem && artistItem.id;
    if (!id) throw new Error('缺少 artist id');
    const j = asJson(await env.request(
      buildUrl('artist.getArtistMoreSong', { artistId: id, page: page || 1, n_song: 20, n_album: 10 }),
      { headers: HDRS, responseType: 'json' }));
    const songs = ((j && (j.topSongs || j.songs)) || []).map(toMusicItem).filter(function (x) { return x.id; });
    return { isEnd: songs.length < 20, musicList: songs };
  },

  async getSheetInfo(sheetItem) {
    const id = sheetItem && sheetItem.id;
    if (!id) throw new Error('缺少 playlist id');
    const j = asJson(await env.request(
      buildUrl('playlist.getDetails', { listid: id }), { headers: HDRS, responseType: 'json' }));
    const songs = ((j && j.songs) || []).map(toMusicItem).filter(function (x) { return x.id; });
    return { isEnd: true, sheetItem: sheetItem, musicList: songs };
  },

  async getTopLists() {
    const j = asJson(await env.request(buildUrl('content.getTrending', {}), { headers: HDRS, responseType: 'json' }));
    const arr = Array.isArray(j) ? j : ((j && j.data) || []);
    const songs = arr.map(toMusicItem).filter(function (x) { return x.id; });
    return [{
      title: 'JioSaavn 热门',
      data: [{ id: 'trending', title: 'Trending Now', _songs: songs }],
    }];
  },
};
