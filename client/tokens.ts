// Every size in the app. Styles use these, never a raw number: a new value goes here first.

/** Gaps, paddings, margins. */
export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24 };

export const radius = {
  /** Buttons, inputs, icon buttons. */
  control: 10,
  /** Cards, notices. */
  surface: 14,
};

export const borderWidth = 1;

/** The smallest thing a finger can hit (Android and WCAG: 44 to 48). */
export const controlHeight = 44;

export const fontSize = {
  /** Field errors. */
  sm: 13,
  /** Body, labels, buttons, inputs. */
  md: 14,
  /** Page and card titles. */
  title: 24,
  /** The AREA name on the home page. */
  display: 32,
};

export const lineHeight = { md: 20 };

export const icon = {
  size: { sm: 16, md: 20 },
  stroke: 1.75,
};

/** Pressed, busy or disabled. */
export const dimmed = 0.6;

/** Forms and single-column pages. */
export const formWidth = 420;

/** Lists: wide enough for a row's name and actions on one line. */
export const pageWidth = 720;
