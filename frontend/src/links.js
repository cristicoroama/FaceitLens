/**
 * Shared outbound links, in one place.
 *
 * These used to be duplicated between App.jsx and Feedback.jsx, which is how
 * the stale "referenced here and in Feedback.jsx only" comment drifted out of
 * date. Importing from here also keeps components out of a circular import
 * with App.jsx.
 */

// Permanent invite: never expires, unlimited uses.
export const DISCORD_INVITE = "https://discord.gg/p5GeaTEYdt";

// "Add to Discord" for the FaceitLens bot (install settings live in the Developer Portal).
export const DISCORD_BOT_INVITE = "https://discord.com/oauth2/authorize?client_id=1574897964998987867";

export const GITHUB_REPO = "https://github.com/cristicoroama/FaceitLens";
export const CONTACT_EMAIL = "coroamamh@gmail.com";

// Was hardcoded in SiteFooter.jsx only; the top bar links to it too now, and
// two copies of a handle is one copy too many.
export const TELEGRAM_URL = "https://t.me/cristicor1";

// Was inline in App.jsx only; the floating dock links to it too now.
export const COFFEE_URL = "https://buymeacoffee.com/lordukiki";

export const CLASH_LINK = "https://trk.clash.gg/click?o=2&a=1217&c=200&link_id=165";
