import React from 'react';
import { HomePage } from './HomePage';

/** Preserves direct /about deep links by loading the connected experience scrolled to About. */
export function AboutPage() {
  return <HomePage initialSection="about" />;
}
