import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, AlertTriangle, CheckCircle2, Maximize2 } from 'lucide-react';
import Badge from '../../components/ui/Badge';
import BenchmarkBanner from '../../components/BenchmarkBanner';
import ImageUploader from '../../components/ImageUploader';
import ResultCard from '../../components/ResultCard';
import AttentionHeatmap from '../../components/AttentionHeatmap';
import TestGallery from '../../components/TestGallery';
import { useDetection } from '../../context/DetectionContext';

export default function DetectPage() {
  const {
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
    setLoadedClasses,
    runAnalysis,
    handleFileSelect,
    handleClear,
    handleNextSample,
  } = useDetection();

  return (
    <>
      <div className="ls-toolbar">
        <div>
          <span className="ls-mono-label">LIVE FASTAPI INFERENCE</span>
          <h1 className="ls-page-title" style={{ marginTop: 4 }}>Detection Workspace</h1>
          <p className="ls-page-sub">
            Upload a rice leaf image or pick a held-out test specimen to run real-time ViT-B/16 → GRU classification and attention rollout.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <Badge tone="primary">VIT-B/16 → GRU</Badge>
          {savedRecord && (
            <Link to={`/dashboard/history/${savedRecord.id}`} className="ls-btn ls-btn--secondary ls-btn--sm">
              <CheckCircle2 size={14} color="var(--c-success)" />
              <span>Saved to History</span>
            </Link>
          )}
          {diagnosticResult && (
            <Link to="/dashboard/detect/result" className="ls-btn ls-btn--secondary ls-btn--sm">
              <Maximize2 size={14} />
              <span>Full Results View</span>
            </Link>
          )}
        </div>
      </div>

      {persistenceWarning && (
        <div className="ls-alert ls-alert--warning" role="status">
          <AlertTriangle size={16} />
          <span>{persistenceWarning}</span>
        </div>
      )}

      <BenchmarkBanner />

      <div className="lv-workspace">
        <div>
          <ImageUploader
            selectedFile={selectedFile}
            previewUrl={previewUrl}
            imageMeta={imageMeta}
            imageSource={imageSource}
            groundTruth={groundTruth}
            onFileSelect={handleFileSelect}
            onClear={handleClear}
            onAnalyze={() => runAnalysis(selectedFile)}
            isAnalyzing={isAnalyzing}
          />
          {errorMessage && (
            <div className="lv-error" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 1 }} />
              <span><strong>Error: </strong>{errorMessage}</span>
            </div>
          )}
        </div>

        <div>
          <ResultCard
            result={diagnosticResult}
            imageSource={imageSource}
            groundTruth={groundTruth}
            onReset={handleClear}
            isAnalyzing={isAnalyzing}
            onNextSample={handleNextSample}
          />
        </div>
      </div>

      {diagnosticResult?.heatmap_base64 && (
        <AttentionHeatmap
          originalUrl={previewUrl}
          heatmapBase64={diagnosticResult.heatmap_base64}
          pureHeatmapBase64={diagnosticResult.pure_heatmap_base64}
          description={diagnosticResult.description}
        />
      )}

      <TestGallery
        onSelectSample={handleFileSelect}
        selectedFilename={selectedFile?.name}
        isAnalyzing={isAnalyzing}
        onSamplesLoaded={setLoadedClasses}
      />
    </>
  );
}
