/** Loading a cited course PDF, and the link to open it in its own tab. */
import { useEffect, useState } from 'react';
import api, { responseError } from './api';
import { sourceError } from './sourceError';


/** Load the PDF of a document revision (authorized by the chat session) as a blob URL. */
export function useSourcePdf(documentId, sessionId, revisionId) {
  const [pdfUrl, setPdfUrl] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    if (!documentId || !sessionId) return;
    const controller = new AbortController();
    let objectUrl;
    setPdfUrl(null);
    setError(null);
    const query = new URLSearchParams({ session_id: sessionId });
    if (revisionId) query.set('revision_id', revisionId);
    (async () => {
      try {
        const res = await api.raw(`/api/documents/${encodeURIComponent(documentId)}/pdf?${query}`, {
          signal: controller.signal,
        });
        if (!res.ok) throw await responseError(res);
        if (!(res.headers.get('Content-Type') || '').includes('application/pdf')) {
          throw new Error('The source is not a PDF');
        }
        const blob = await res.blob();
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob);
        setPdfUrl(objectUrl);
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(sourceError(err, 'This document is no longer available to you.', err.message || 'Could not open the PDF.'));
        }
      }
    })();
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [documentId, sessionId, revisionId]);
  return { pdfUrl, error };
}

export function sourceHref({ documentId, revisionId, sessionId, page }) {
  const query = new URLSearchParams({ session_id: sessionId, page: String(page) });
  if (revisionId) query.set('revision_id', revisionId);
  return `/source/${encodeURIComponent(documentId)}?${query}`;
}

const MAX_PAGE_CACHE = 24;
const pageImageCache = new Map();

function rememberPageImage(key, url) {
  if (pageImageCache.has(key)) pageImageCache.delete(key);
  pageImageCache.set(key, url);
  while (pageImageCache.size > MAX_PAGE_CACHE) {
    const oldestKey = pageImageCache.keys().next().value;
    const oldestUrl = pageImageCache.get(oldestKey);
    pageImageCache.delete(oldestKey);
    if (oldestUrl) URL.revokeObjectURL(oldestUrl);
  }
}

/** One page of a revision as an image (for hover previews & highlight view), cached as a blob URL. */
export function usePageImage(documentId, revisionId, page, sessionId) {
  const cacheKey = documentId && revisionId && sessionId && page
    ? `${documentId}:${revisionId}:${page}:${sessionId}` : null;
  const cached = cacheKey ? pageImageCache.get(cacheKey) || null : null;
  const [imageUrl, setImageUrl] = useState(cached);
  const [error, setError] = useState(null);
  useEffect(() => {
    if (!cacheKey) {
      setImageUrl(null);
      setError(null);
      return undefined;
    }
    const hit = pageImageCache.get(cacheKey);
    if (hit) {
      rememberPageImage(cacheKey, hit);
      setImageUrl(hit);
      setError(null);
      return undefined;
    }
    const controller = new AbortController();
    setImageUrl(null);
    setError(null);
    const url = `/api/documents/${encodeURIComponent(documentId)}/revisions/${encodeURIComponent(revisionId)}`
      + `/pages/${encodeURIComponent(page)}/image?session_id=${encodeURIComponent(sessionId)}`;
    api.raw(url, { signal: controller.signal }).then(async (res) => {
      if (!res.ok) throw await responseError(res);
      const blob = await res.blob();
      if (controller.signal.aborted) return;
      const objectUrl = URL.createObjectURL(blob);
      rememberPageImage(cacheKey, objectUrl);
      setImageUrl(objectUrl);
    }).catch((err) => {
      if (!controller.signal.aborted) {
        setError(sourceError(err, 'This page is no longer available to you.', 'Could not show the page.'));
      }
    });
    return () => {
      controller.abort();
    };
  }, [cacheKey, documentId, revisionId, page, sessionId]);
  return { imageUrl, error };
}
