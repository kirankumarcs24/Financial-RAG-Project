import React from 'react';
import { HomePage } from './HomePage';

/** Preserves direct /ask deep links by loading the connected experience scrolled to Query. */
export function AskPage() {
  return <HomePage initialSection="query" />;
}
