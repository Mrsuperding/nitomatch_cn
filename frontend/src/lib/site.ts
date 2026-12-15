/** Version of the app, injected from package.json by Vite. */
export const VERSION = __APP_VERSION__
/** a beta version: the top bar says "Beta" rather than a number */
export const BETA = /-beta\b/.test(VERSION)
/** for display: "Beta", or "v1.0" (the patch number only matters in the changelog) */
export const VERSION_LABEL = BETA ? 'Beta' : `v${VERSION.split('-')[0].split('.').slice(0, 2).join('.')}`
