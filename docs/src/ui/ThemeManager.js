/**
 * Apple / Vercel / Google restrained theme controller (Studio Dark + Gallery Light + Cinema HUD toggle).
 */
export class ThemeManager {
  constructor(onThemeChange) {
    this.onThemeChange = onThemeChange;
    this.isLight = localStorage.getItem('spatialforge_theme') === 'light';
    this.hudHidden = false;
    this._applyDom();
  }

  _applyDom() {
    document.documentElement.dataset.theme = this.isLight ? 'light' : 'dark';
    document.body.classList.toggle('hud-hidden', this.hudHidden);
  }

  toggleTheme() {
    this.isLight = !this.isLight;
    localStorage.setItem('spatialforge_theme', this.isLight ? 'light' : 'dark');
    this._applyDom();
    if (this.onThemeChange) this.onThemeChange(this.isLight);
    return this.isLight;
  }

  setLight(light) {
    this.isLight = Boolean(light);
    localStorage.setItem('spatialforge_theme', this.isLight ? 'light' : 'dark');
    this._applyDom();
    if (this.onThemeChange) this.onThemeChange(this.isLight);
  }

  toggleHud() {
    this.hudHidden = !this.hudHidden;
    this._applyDom();
    return this.hudHidden;
  }

  setHudHidden(hidden) {
    this.hudHidden = Boolean(hidden);
    this._applyDom();
  }
}
