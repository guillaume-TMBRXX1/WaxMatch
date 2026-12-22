export type Platform = "vinted" | "leboncoin" | "2ememain" | "discogs" | "ebay";

export interface DiscogsMatch {
  found: boolean;
  id?: number | null;
  title?: string | null;
  url?: string | null;
  marketplace_url?: string | null;
  genres: string[];
  styles: string[];
}

export interface Album {
  spotify_id: string;
  title: string;
  title_clean: string;
  artists: string[];
  primary_artist: string;
  album_type: string;
  release_year: number | null;
  label: string | null;
  cover_url: string | null;
  spotify_url: string | null;
  added_at: string | null;
  genres: string[];
  styles: string[];
  discogs: DiscogsMatch | null;
}

export interface Listing {
  platform: Platform;
  external_id: string;
  title: string;
  url: string;
  price: number | null;
  price_type: string | null;
  total_known: number | null;
  condition: string | null;
  photo_url: string | null;
  format_hint: string | null;
  city: string | null;
  seller_name: string | null;
  seller_is_pro: boolean | null;
  stock?: number | null;
  shipping_cost?: number | null;
  score: number;
  delivered_total: number | null;
  delivery_mode: "main propre" | "envoi" | null;
  shipping_estimate: number | null;
  distance_km: number | null;
  pickup_possible: boolean;
  components: Record<string, number>;
  grade?: string | null;
  reference?: number | null;
  notes: string[];
  also_on: string[];
  under_target?: boolean;
}

export interface AlbumListings {
  spotify_id: string;
  artist: string;
  title: string;
  discogs_reference: number | null;
  discogs_by_condition?: Record<string, number>;
  target_price?: number | null;
  listings: Listing[];
  unreachable: Listing[];
  discogs_market?: DiscogsMarketItem[];
  searches: { platform: Platform; raw_count: number; error: string | null; from_cache: boolean }[];
}

export interface DiscogsMarketItem {
  external_id: string;
  title: string;
  url: string;
  price: number | null;
  format_hint: string | null;
  stock?: number | null;
}

export interface BestRow {
  spotify_id: string;
  artist: string;
  title: string;
  cover_url: string | null;
  offers_count: number;
  discogs_reference: number | null;
  vs_discogs: number | null;
  target_price?: number | null;
  under_target?: boolean;
  best: Listing;
}

export interface Favorite {
  spotify_id: string;
  artist: string;
  album_title: string;
  cover_url: string | null;
  listing: Listing;
  saved_at: number;
  status: "en ligne" | "disparue" | "à vérifier";
  current_price: number | null;
  price_change: number | null;
  last_checked: number | null;
}

export interface Opportunity {
  key: string;
  watch_key: string;
  artist: string;
  title: string;
  cover_url: string | null;
  listing: Listing;
  grade: string;
  buy_total: number;
  resale_estimate: number;
  resale_basis: string;
  margin: number;
  roi: number;
  demand: number;
  risks: string[];
  status: "active" | "disparue";
  first_seen: number;
  last_seen: number;
  decision: "gardee" | "ecartee" | null;
  decision_reason: string | null;
  source: "disque" | "balayage";
  needs_check?: boolean;
  buy_price: number | null;
  buy_fee: number | null;
  buy_shipping: number | null;
  delivery_mode: string | null;
  packaging: number;
  comparables: { platform: string; title: string; url: string; price: number; condition: string | null }[];
  vinted_median: number | null;
  discogs_by_condition: Record<string, number>;
  discogs_lowest: number | null;
  discogs_for_sale: number | null;
  discogs_url: string | null;
}

export interface WatchItem {
  key: string;
  artist: string;
  title: string;
  discogs_id: number;
  year: number | null;
  styles: string[];
  want: number;
  have: number;
  demand: number;
  last_scanned: number | null;
  discovered?: boolean;
}

export interface ResaleSettings {
  genre: string;
  styles: string[];
  extra_genres: string[];
  watchlist_size: number;
  min_margin: number;
  min_roi: number;
  max_buy: number;
  packaging: number;
  vinted_discount: number;
  discogs_to_vinted: number;
  platforms: ("vinted" | "2ememain" | "ebay" | "leboncoin")[];
  daily_apify_runs: number;
  daily_budget_usd: number;
  comparables_max_items: number;
  comparables_cache_days: number;
  min_grade: "G+" | "VG" | "VG+" | "NM";
  require_confirmed_vinyl: boolean;
  allow_no_sleeve: boolean;
  exclude_lots: boolean;
  exclude_reissues: boolean;
  exclude_mixed: boolean;
  sweep_queries: string[];
  sweep_max_items: number;
  verify_top: number;
  require_vinted_comparables: boolean;
  sweep_platforms: ("ebay" | "vinted" | "2ememain")[];
  ebay_sweep_queries: string[];
  ebay_marketplaces: string[];
  ebay_sweep_max_items: number;
  allow_pistes: boolean;
  min_comparables: number;
  discover_new_albums: boolean;
  identify_unmatched: boolean;
  discovery_min_want: number;
  discovery_max_lookups: number;
}

export interface ResaleStats {
  watched: number;
  to_review: number;
  kept: number;
  dismissed: number;
  dismissed_reasons: Record<string, number>;
  scanned: number;
  active: number;
  active_margin_total: number;
  best_margin: number;
  seen_total: number;
  seen_last_7_days: number;
  margin_seen_last_7_days: number;
  gone: number;
  observing_since: number | null;
  apify_runs_today: number;
  apify_daily_cap: number;
  apify_day?: string;
  sweep_cost?: number;
  pistes?: number;
  spent_today?: number;
  spent_month?: number;
  daily_budget?: number;
  sweep_cost_usd?: number;
  ebay_configured: boolean;
}

export interface ResaleStatus {
  running: boolean;
  phase: string;
  total: number;
  done: number;
  opportunities: number;
  new_opportunities: number;
  gone: number;
  apify_runs: number;
  errors: number;
  last_error: string | null;
  filtered?: Record<string, number>;
  discovered?: number;
  cost?: number;
  filtered_total?: number;
  ebay_calls?: number;
  listings_seen?: number;
  identify_lookups?: number;
}

export interface UserSettings {
  city: string | null;
  country: string;
  pickup_radius_km: number;
  priority: "price" | "balanced_price" | "balanced" | "pickup";
  platforms: Platform[];
  location_label?: string | null;
}

export interface Me {
  spotify_user_id: string;
  display_name: string | null;
}

export interface ScanStatus {
  running: boolean;
  phase: string;
  total: number;
  done: number;
  albums_with_offers: number;
  listings_found: number;
  errors: number;
  last_error: string | null;
}

// ---------------------------------------------------------------- Culture

export interface CultureRef {
  kind: "artist" | "label";
  id: number | null;
  name: string;
  active: boolean | null;
  in_library: number;
}

export interface CultureWork {
  artist: string;
  title: string;
  year: number | null;
  role: string | null;
  discogs_url: string | null;
  in_library: boolean;
  artist_in_library: boolean;
  spotify_id: string | null;
  fiche: string | null;
}

export interface SearchHit {
  fiche: string;
  artist: string;
  title: string;
  year: number | null;
  cover_url: string | null;
  styles: string[];
  in_library: boolean;
  spotify_id: string | null;
}

export interface Wiki {
  title: string;
  extract: string;
  url: string;
  lang: string;
}

export interface MbLink {
  label: string;
  url: string;
}

export interface MbMember {
  name: string;
  mbid: string;
  period: string | null;
  instruments: string[];
  active: boolean;
  original: boolean;
  discogs_id: number | null;
  in_library: number;
}

export interface MbArtist {
  mbid: string;
  url: string;
  kind: string | null;
  disambiguation: string | null;
  disambiguation_fr: string | null;
  facts: string[];
  genres: string[];
  members: MbMember[];
  member_of: MbMember[];
  links: MbLink[];
  annotation: string;
  annotation_fr: string | null;
}

export interface MbLabel {
  mbid: string;
  url: string;
  facts: string[];
  founders: string[];
  genres: string[];
  links: MbLink[];
  annotation: string;
  annotation_fr: string | null;
}

export interface MbSession {
  step: string;
  place: string;
  area: string | null;
  dates: string | null;
}

export interface MbPlayer {
  name: string;
  instruments: string[];
  tracks: string[];
  in_library: number;
}

export interface MbTrack {
  position: string;
  title: string;
  length: string;
  writers: string[];
  cover: boolean;
  samples: string[];
  sampled_by: string[];
}

export interface MbAlbum {
  mbid: string;
  url: string;
  first_release: string | null;
  kind: string | null;
  genres: string[];
  rating: number | null;
  votes: number;
  lists: string[];
  recorded: string | null;
  sessions: MbSession[];
  players: MbPlayer[];
  tracks: MbTrack[];
  links: MbLink[];
  wiki: Wiki | null;
  wikipedia: string[];
  annotation: string;
  annotation_fr: string | null;
}

export interface Rating {
  publication: string;
  score: string;
  value: number | null;
  url: string | null;
}

export interface Review {
  publication: string;
  author: string | null;
  date: string | null;
  score: string | null;
  excerpt: string;
  excerpt_fr: string | null;
  url: string | null;
}

export interface Reception {
  ratings: Rating[];
  aggregate: string | null;
  highlights: Review[];
  summary: string;
  summary_fr: string | null;
  lang: string;
  sources: MbLink[];
}

export interface ArtistCard {
  id: number;
  name: string;
  real_name: string | null;
  profile: string;
  profile_fr: string | null;
  wiki: Wiki | null;
  members: CultureRef[];
  groups: CultureRef[];
  aliases: CultureRef[];
  links: string[];
  discogs_url: string | null;
  image_url: string | null;
  mb: MbArtist | null;
}

export interface LabelArtist {
  name: string;
  titles: string[];
  want: number;
  in_library: number;
  spotify_id: string | null;
}

export interface LabelCard {
  id: number;
  name: string;
  profile: string;
  profile_fr: string | null;
  wiki: Wiki | null;
  parent: CultureRef | null;
  sublabels: CultureRef[];
  artists: LabelArtist[];
  links: string[];
  discogs_url: string | null;
  image_url: string | null;
  mb: MbLabel | null;
}

export interface CreditPerson {
  id: number | null;
  name: string;
  roles: string[];
  tracks: string | null;
  in_library: number;
}

export interface CultureConnection {
  kind: "label" | "person" | "members" | "groups" | "studio" | "library";
  title: string;
  sentence: string;
  ref: CultureRef | null;
  works: CultureWork[];
}

export interface StoryText {
  text: string;
  model: string;
  created_at: number;
}

export interface AlbumStory {
  spotify_id: string;
  in_library: boolean;
  title: string;
  artist: string;
  cover_url: string | null;
  spotify_url: string | null;
  year: number | null;
  released: string | null;
  country: string | null;
  genres: string[];
  styles: string[];
  found: boolean;
  discogs_url: string | null;
  notes: string;
  notes_fr: string | null;
  catno: string | null;
  label: LabelCard | null;
  studios: string[];
  artist_card: ArtistCard | null;
  credits: { category: string; label: string; people: CreditPerson[] }[];
  tracks: { position: string; title: string; duration: string; writers: string[] }[];
  connections: CultureConnection[];
  discoveries: CultureWork[];
  mb: MbAlbum | null;
  reception: Reception | null;
  text: StoryText | null;
}

export interface ArtistStory {
  card: ArtistCard;
  albums: CultureWork[];
  credits: CultureWork[];
  library: CultureWork[];
}

export interface LabelStory {
  card: LabelCard;
  library: CultureWork[];
}

export interface CultureStatus {
  writer: boolean;
  model: string;
  translator: "deepl" | "claude" | null;
  discogs: boolean;
  musicbrainz: boolean;
}

export interface SpotifyCandidate {
  spotify_id: string;
  title: string;
  artist: string;
  year: number | null;
  album_type: string | null;
  total_tracks: number | null;
  cover_url: string | null;
  url: string | null;
  score: number;
  in_library: boolean;
}
