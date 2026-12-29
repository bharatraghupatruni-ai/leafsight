/**
 * LEAFSIGHT Frontend Configuration
 * Centralized API configuration, disease catalog metadata, and verified benchmarks.
 */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

export const CLASS_ORDER = ["Bacterialblight", "Blast", "Brownspot", "Tungro"];

export const DISEASE_INFO = {
  Bacterialblight: {
    code: "Bacterialblight",
    slug: "bacterial-blight",
    classIndex: "01 / 04",
    displayName: "Bacterial Blight",
    pathogen: "Xanthomonas oryzae pv. oryzae",
    symptoms: "Water-soaked streaks on leaf blades that enlarge and turn yellowish-white with wavy margins.",
    management: "Use resistant cultivars, balanced nitrogen fertilization, and ensure field drainage.",
    prevention: "",
    severity: "High",
    severityTone: "error",
    color: "#e11d48",
    bgColor: "#ffe4e6",
    sampleThumb: "/samples/Bacterialblight.jpg",
  },
  Blast: {
    code: "Blast",
    slug: "rice-blast",
    classIndex: "02 / 04",
    displayName: "Rice Blast",
    pathogen: "Magnaporthe oryzae (Pyricularia oryzae)",
    symptoms: "Spindle-shaped or diamond-shaped lesions with grayish centers and dark brown borders on leaves.",
    management: "Apply recommended fungicides (e.g. Tricyclazole), avoid excess nitrogen, maintain continuous flood.",
    prevention: "",
    severity: "Critical",
    severityTone: "error",
    color: "#ea580c",
    bgColor: "#ffedd5",
    sampleThumb: "/samples/Blast.jpg",
  },
  Brownspot: {
    code: "Brownspot",
    slug: "brown-spot",
    classIndex: "03 / 04",
    displayName: "Brown Spot",
    pathogen: "Bipolaris oryzae (Cochliobolus miyabeanus)",
    symptoms: "Circular to oval brown lesions with yellow halos distributed across the leaf blade.",
    management: "Improve soil fertility (potassium & micronutrients), treat seeds before sowing, manage water levels.",
    prevention: "",
    severity: "Moderate",
    severityTone: "warning",
    color: "#d97706",
    bgColor: "#fef3c7",
    sampleThumb: "/samples/Brownspot.jpg",
  },
  Tungro: {
    code: "Tungro",
    slug: "tungro",
    classIndex: "04 / 04",
    displayName: "Rice Tungro Disease",
    pathogen: "Rice tungro bacilliform virus & spherical virus (vectored by Green Leafhopper)",
    symptoms: "Stunted growth, reduced tillering, and yellow-orange discoloration starting from leaf tips.",
    management: "Control green leafhopper vectors, practice synchronous planting, rogue infected stubble.",
    prevention: "",
    severity: "Severe",
    severityTone: "error",
    color: "#9333ea",
    bgColor: "#f3e8ff",
    sampleThumb: "/samples/Tungro.jpg",
  },
};

export const DISEASE_LIST = CLASS_ORDER.map((code) => DISEASE_INFO[code]);

export function getDiseaseBySlug(slug) {
  if (!slug) return null;
  const normalized = slug.toLowerCase();
  return (
    DISEASE_LIST.find(
      (item) => item.slug === normalized || item.code.toLowerCase() === normalized
    ) || null
  );
}

/**
 * Verified held-out test-set metrics sourced from outputs/test_results.json.
 * Per-class support: Bacterialblight 200, Blast 144, Brownspot 180, Tungro 197 (total 721).
 */
export const MODEL_BENCHMARKS = {
  accuracy: "99.86%",
  macroF1: "99.85%",
  macroPrecision: "99.83%",
  macroRecall: "99.88%",
  correctPredictions: "720 / 721",
  testTotal: "721",
  datasetSplit: "70% Train / 15% Val / 15% Test",
  architecture: "ViT-B/16 → GRU → Linear Classifier",
  inputResolution: "224 × 224 RGB",
  patchTokens: "196 (14 × 14 grid)",
};
