/**
 * Brand identity configuration — single place to update the product name,
 * tagline and palette when STEPWISE is replaced or rebranded.
 * SVG assets live in public/assets/brand/.
 */
export const BRAND = {
  name: "STEPWISE",
  tagline: "One step at a time. Together.",
  colors: {
    primary: "#2563EB", // Blue
    secondary: "#315A91", // Dark Blue (dark mode primary)
    background: "#F7F9FC", // Light Blue background
    accent: "#DB6B27", // Orange accent
  },
  assets: {
    logo: "/assets/brand/stepwise-logo.svg",
    logoLight: "/assets/brand/stepwise-logo-light.svg",
    logoDark: "/assets/brand/stepwise-logo-dark.svg",
    logoTagline: "/assets/brand/stepwise-logo-tagline.svg",
    icon: "/assets/brand/stepwise-icon.svg",
    iconDark: "/assets/brand/stepwise-icon-dark.svg",
    favicon: "/assets/brand/favicon.svg",
  },
} as const;
