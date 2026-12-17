import type { MetadataRoute } from "next";

/** Rend le site installable : sur iPhone, Safari > Partager > « Sur l'écran d'accueil ». */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "WaxMatch",
    short_name: "WaxMatch",
    description: "Ta bibliothèque Spotify associée aux meilleures offres de vinyles d'occasion.",
    lang: "fr",
    id: "/",
    start_url: "/",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#EFEDE8",
    theme_color: "#17324D",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
