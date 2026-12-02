import React from 'react';
import { HomePage } from './HomePage';

/** Preserves direct /library deep links by loading the connected experience scrolled to The Regulatory Library. */
export function DocumentLibraryPage() {
  return <HomePage initialSection="library" />;
}
