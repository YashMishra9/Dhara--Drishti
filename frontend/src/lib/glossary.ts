/**
 * Shared plain-English explanations for core scientific terms retained across Dhara-Drishti.
 * Keeps scientific identity intact while helping first-time visitors understand what each term means.
 */
export const PLAIN_GLOSSARY = {
  landSubsidence: {
    term: "Land Subsidence",
    summary:
      "The gradual sinking or settling of the ground surface, often driven in cities by groundwater pumping, soil compaction, or heavy construction.",
  },
  sentinel1: {
    term: "Sentinel-1",
    summary:
      "European Space Agency radar satellites operating on fixed repeat orbits (nominal 6-day revisit restored globally by Sentinel-1C/1D on 24 June 2026; 12-day single-satellite spacing in our 2021–2022 Delhi study).",
  },
  sar: {
    term: "SAR (Synthetic Aperture Radar)",
    summary:
      "Satellite imaging radar that sends microwave signals to Earth and works day and night, even through clouds or monsoon haze.",
  },
  insar: {
    term: "InSAR (Interferometric Synthetic Aperture Radar)",
    summary:
      "A technique that compares two SAR images of the same area taken at different dates to detect millimetre-scale ground shifts.",
  },
  interferogram: {
    term: "Interferogram",
    summary:
      "An image created by comparing two radar observations of the same area. It helps reveal changes in the ground surface.",
  },
  coherence: {
    term: "Coherence",
    summary:
      "Shows how consistently the radar signal was recorded across two satellite observations. Higher coherence generally means more reliable phase information.",
  },
  phaseUnwrapping: {
    term: "Phase Unwrapping",
    summary:
      "Converts wrapped phase measurements into a continuous surface representation that can be used to estimate ground movement.",
  },
  sbas: {
    term: "SBAS (Small Baseline Subset)",
    summary:
      "A method that combines multiple satellite observations taken close together in time and position to track gradual ground movement over time.",
  },
  isce2: {
    term: "ISCE2",
    summary:
      "Open-source NASA/JPL radar software used to precisely align satellite images and generate interferograms.",
  },
  mintpy: {
    term: "MintPy",
    summary:
      "Open-source software that combines unwrapped interferograms to calculate ground movement rates and changes over time.",
  },
  los: {
    term: "Line-of-Sight (LOS)",
    summary:
      "Ground movement measured along the satellite's angled radar beam rather than strictly straight down. Negative values move away from the satellite (consistent with sinking); positive values move toward it.",
  },
} as const;
