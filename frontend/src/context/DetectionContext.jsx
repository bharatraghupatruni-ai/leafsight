import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { API_BASE_URL } from '../config';
import { apiFetch } from '../utils/api';
import { useAuth } from './AuthContext';

const ALLOWED_EXTENSIONS = new Set(['.png', '.jpg', '.jpeg', '.webp', '.bmp']);
const ALLOWED_MIME_TYPES = new Set([
  'image/png',
  'image/jpeg',
  'image/jpg',
  'image/webp',
  'image/bmp',
]);

function isSupportedImageFile(file) {
  const name = (file.name || '').toLowerCase();
  const dotIdx = name.lastIndexOf('.');
  const ext = dotIdx >= 0 ? name.slice(dotIdx) : '';
  const mime = (file.type || '').toLowerCase().trim();

  if (ext && !ALLOWED_EXTENSIONS.has(ext)) return false;
  if (mime && mime !== 'application/octet-stream' && !ALLOWED_MIME_TYPES.has(mime)) return false;
  return Boolean((ext && ALLOWED_EXTENSIONS.has(ext)) || (mime && ALLOWED_MIME_TYPES.has(mime)));
}

function formatSize(bytes) {
  if (!bytes) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function makeIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

const DetectionContext = createContext(null);

export function DetectionProvider({ children }) {
  const { user, isAuthenticated, serviceStatus } = useAuth();
  const activeUserId = isAuthenticated ? (user?.id || null) : null;
  const [backendStatus, setBackendStatus] = useState({
    status: 'checking',
    model_loaded: false,
    device: 'cpu',
    database: 'unconfigured',
  });
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [imageMeta, setImageMeta] = useState({ width: 0, height: 0, size: '' });
  const [imageSource, setImageSource] = useState(null);
  const [groundTruth, setGroundTruth] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [diagnosticResult, setDiagnosticResult] = useState(null);
  const [savedRecord, setSavedRecord] = useState(null);
  const [persistenceWarning, setPersistenceWarning] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [loadedClasses, setLoadedClasses] = useState([]);

  const activeFileRef = useRef(null);
  const previewUrlRef = useRef(null);
  const imageSourceRef = useRef(null);
  const abortControllerRef = useRef(null);
  const sampleAbortRef = useRef(null);
  const requestIdRef = useRef(0);
  const isAnalyzingRef = useRef(false);
  const isFetchingSampleRef = useRef(false);
  const activeUserIdRef = useRef(activeUserId);
  const prevUserIdRef = useRef(activeUserId);

  useEffect(() => {
    activeUserIdRef.current = activeUserId;
  }, [activeUserId]);

  const revokePreviewUrl = useCallback(() => {
    if (previewUrlRef.current && previewUrlRef.current.startsWith('blob:')) {
      URL.revokeObjectURL(previewUrlRef.current);
    }
    previewUrlRef.current = null;
  }, []);

  const cancelActiveRequest = useCallback(() => {
    requestIdRef.current += 1;
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    if (sampleAbortRef.current) {
      sampleAbortRef.current.abort();
      sampleAbortRef.current = null;
    }
    isFetchingSampleRef.current = false;
  }, []);

  useEffect(() => {
    return () => {
      cancelActiveRequest();
      revokePreviewUrl();
    };
  }, [cancelActiveRequest, revokePreviewUrl]);

  // Live backend health poll
  useEffect(() => {
    let mounted = true;
    const check = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/health`);
        if (res.ok) {
          const data = await res.json();
          if (mounted) setBackendStatus(data);
        } else {
          if (mounted) setBackendStatus({ status: 'error', model_loaded: false, device: 'unknown', database: 'disconnected' });
        }
      } catch {
        if (mounted) setBackendStatus({ status: 'offline', model_loaded: false, device: 'unknown', database: 'disconnected' });
      }
    };
    check();
    const id = setInterval(check, 15000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const runAnalysis = useCallback(
    async (fileToAnalyze, sourceOverride = null) => {
      const file = fileToAnalyze || activeFileRef.current;
      if (!file) return;

      cancelActiveRequest();
      const requestId = requestIdRef.current;
      const requestUserId = activeUserIdRef.current;
      const controller = new AbortController();
      abortControllerRef.current = controller;

      isAnalyzingRef.current = true;
      setIsAnalyzing(true);
      setErrorMessage('');
      setDiagnosticResult(null);
      setSavedRecord(null);
      setPersistenceWarning('');

      const activeSource = sourceOverride || imageSourceRef.current || 'EXTERNAL IMAGE';
      const sourceType = activeSource === 'VERIFIED TEST SAMPLE' ? 'sample' : 'upload';
      const shouldPersist = Boolean(requestUserId) && serviceStatus.db_connected;

      try {
        const fd = new FormData();
        fd.append('file', file);

        let data;
        if (shouldPersist) {
          fd.append('source_type', sourceType);
          fd.append('idempotency_key', makeIdempotencyKey());
          data = await apiFetch('/api/predictions', {
            method: 'POST',
            body: fd,
            signal: controller.signal,
          });
        } else {
          const res = await fetch(`${API_BASE_URL}/api/explain`, {
            method: 'POST',
            body: fd,
            cache: 'no-store',
            signal: controller.signal,
          });
          if (!res.ok) {
            const err = await res.json().catch(() => null);
            throw new Error(err?.detail || 'Inference and explainability failed on server.');
          }
          data = await res.json();
        }

        if (requestId !== requestIdRef.current || activeUserIdRef.current !== requestUserId) return;
        setDiagnosticResult(data);
        if (data?.record) {
          setSavedRecord(data.record);
        }
        if (data?.persistence_warning) {
          setPersistenceWarning(data.persistence_warning);
        }
      } catch (err) {
        if (
          err?.name === 'AbortError' ||
          requestId !== requestIdRef.current ||
          activeUserIdRef.current !== requestUserId
        ) {
          return;
        }
        setErrorMessage(err.message || 'Unable to analyze image. Verify the backend server is running.');
      } finally {
        if (requestId === requestIdRef.current) {
          abortControllerRef.current = null;
          isAnalyzingRef.current = false;
          setIsAnalyzing(false);
        }
      }
    },
    [cancelActiveRequest, serviceStatus.db_connected]
  );

  const handleFileSelect = useCallback(
    (file, source = 'EXTERNAL IMAGE', gt = null, autoAnalyze = false) => {
      if (!file) return;
      if (!isSupportedImageFile(file)) {
        setErrorMessage('Please upload a valid image file (PNG, JPG, JPEG, WEBP, BMP).');
        return;
      }

      cancelActiveRequest();
      isAnalyzingRef.current = false;
      setIsAnalyzing(false);

      setErrorMessage('');
      setSelectedFile(file);
      activeFileRef.current = file;
      imageSourceRef.current = source;
      setImageSource(source);
      setGroundTruth(gt);
      setDiagnosticResult(null);
      setSavedRecord(null);
      setPersistenceWarning('');

      revokePreviewUrl();
      const url = URL.createObjectURL(file);
      previewUrlRef.current = url;
      setPreviewUrl(url);

      const img = new Image();
      img.onload = () => {
        if (activeFileRef.current !== file) return;
        setImageMeta({
          width: img.naturalWidth,
          height: img.naturalHeight,
          size: formatSize(file.size),
        });
      };
      img.src = url;

      if (autoAnalyze) {
        runAnalysis(file, source);
      }
    },
    [cancelActiveRequest, revokePreviewUrl, runAnalysis]
  );

  const handleClear = useCallback(() => {
    cancelActiveRequest();
    isAnalyzingRef.current = false;
    setIsAnalyzing(false);
    revokePreviewUrl();
    setSelectedFile(null);
    activeFileRef.current = null;
    imageSourceRef.current = null;
    setPreviewUrl(null);
    setImageMeta({ width: 0, height: 0, size: '' });
    setImageSource(null);
    setGroundTruth(null);
    setDiagnosticResult(null);
    setSavedRecord(null);
    setPersistenceWarning('');
    setErrorMessage('');
  }, [cancelActiveRequest, revokePreviewUrl]);

  // Immediately wipe all user-specific in-memory detection state & cancel in-flight calls on login/logout/user switch.
  useEffect(() => {
    if (prevUserIdRef.current !== activeUserId) {
      prevUserIdRef.current = activeUserId;
      handleClear();
    }
  }, [activeUserId, handleClear]);

  const handleNextSample = useCallback(async () => {
    if (
      loadedClasses.length === 0 ||
      !activeFileRef.current ||
      isAnalyzingRef.current ||
      isFetchingSampleRef.current
    ) {
      return;
    }

    let candidateList = [];
    if (groundTruth) {
      const clsObj = loadedClasses.find((c) => c.name === groundTruth);
      if (clsObj && clsObj.samples) {
        candidateList = clsObj.samples.map((fname) => ({
          className: clsObj.name,
          filename: fname,
        }));
      }
    }
    if (candidateList.length === 0) {
      loadedClasses.forEach((clsObj) => {
        (clsObj.samples || []).forEach((fname) => {
          candidateList.push({ className: clsObj.name, filename: fname });
        });
      });
    }
    if (candidateList.length === 0) return;

    const currIdx = candidateList.findIndex((item) => item.filename === activeFileRef.current.name);
    const nextItem = candidateList[(currIdx + 1) % candidateList.length];

    isFetchingSampleRef.current = true;
    const sampleUserId = activeUserIdRef.current;
    const sampleController = new AbortController();
    sampleAbortRef.current = sampleController;
    setErrorMessage('');
    try {
      const res = await fetch(`${API_BASE_URL}/api/samples/${nextItem.className}/${nextItem.filename}`, {
        signal: sampleController.signal,
      });
      if (!res.ok) throw new Error('Could not fetch next sample from server.');
      const blob = await res.blob();
      if (activeUserIdRef.current !== sampleUserId || sampleController.signal.aborted) return;
      const lower = nextItem.filename.toLowerCase();
      const mimeType = lower.endsWith('.png')
        ? 'image/png'
        : lower.endsWith('.webp')
          ? 'image/webp'
          : lower.endsWith('.bmp')
            ? 'image/bmp'
            : 'image/jpeg';
      const file = new File([blob], nextItem.filename, { type: mimeType });
      handleFileSelect(file, 'VERIFIED TEST SAMPLE', nextItem.className, true);
    } catch (err) {
      if (err?.name === 'AbortError' || activeUserIdRef.current !== sampleUserId) return;
      setErrorMessage(err.message || 'Could not load the next verified sample from the server.');
    } finally {
      if (sampleAbortRef.current === sampleController) {
        sampleAbortRef.current = null;
      }
      isFetchingSampleRef.current = false;
    }
  }, [loadedClasses, groundTruth, handleFileSelect]);

  return (
    <DetectionContext.Provider
      value={{
        backendStatus,
        selectedFile,
        previewUrl,
        imageMeta,
        imageSource,
        groundTruth,
        isAnalyzing,
        diagnosticResult,
        savedRecord,
        persistenceWarning,
        errorMessage,
        loadedClasses,
        setLoadedClasses,
        setErrorMessage,
        runAnalysis,
        handleFileSelect,
        handleClear,
        handleNextSample,
      }}
    >
      {children}
    </DetectionContext.Provider>
  );
}

export function useDetection() {
  const ctx = useContext(DetectionContext);
  if (!ctx) throw new Error('useDetection must be used within DetectionProvider');
  return ctx;
}
