import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, FileUp, HelpCircle } from 'lucide-react';
import { analyzeInsurancePolicy, deleteInsurancePolicy } from '../api/insuranceClient';
import type { InsurancePolicyUploadResponse, PolicyAnalysisReport } from '../types/insurance';
import type { SectionId } from '../hooks/useActiveSection';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { GeneralInsurancePanel } from '../components/insurance/GeneralInsurancePanel';
import { PolicyUploadPanel } from '../components/insurance/PolicyUploadPanel';
import { PolicyReportPanel } from '../components/insurance/PolicyReportPanel';
import { PolicySuitabilityPanel } from '../components/insurance/PolicySuitabilityPanel';
import { Spinner } from '../components/ui/Spinner';

const SECTION_ROUTE_MAP: Record<SectionId, string> = {
  home: '/',
  query: '/ask',
  library: '/library',
  about: '/about',
};

type InsuranceTab = 'policy' | 'general';

export function InsuranceAnalysisPage() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<InsuranceTab>('general');
  const [uploadedPolicy, setUploadedPolicy] = useState<InsurancePolicyUploadResponse | null>(null);
  const [report, setReport] = useState<PolicyAnalysisReport | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deletedNotice, setDeletedNotice] = useState<string | null>(null);

  const handleNavigateSection = (id: SectionId) => {
    navigate(SECTION_ROUTE_MAP[id]);
  };

  const runAnalysis = async (policyId: string) => {
    setAnalyzing(true);
    setAnalyzeError(null);
    try {
      const rep = await analyzeInsurancePolicy(policyId, true);
      setReport(rep);
    } catch (err) {
      setAnalyzeError(
        err instanceof Error ? err.message : 'Unable to generate policy breakdown report.',
      );
    } finally {
      setAnalyzing(false);
    }
  };

  const handlePolicyUploaded = (res: InsurancePolicyUploadResponse) => {
    setDeletedNotice(null);
    setUploadedPolicy(res);
    setActiveTab('policy');
    runAnalysis(res.policy.policy_id);
  };

  const handleDeletePolicy = async () => {
    if (!uploadedPolicy) return;
    const pid = uploadedPolicy.policy.policy_id;
    const name = uploadedPolicy.policy.policy_name;
    setDeleting(true);
    setAnalyzeError(null);
    try {
      const res = await deleteInsurancePolicy(pid);
      setUploadedPolicy(null);
      setReport(null);
      setDeletedNotice(res.message || `Deleted '${name}' from this session.`);
    } catch (err) {
      setAnalyzeError(
        err instanceof Error ? err.message : 'Unable to delete the uploaded policy session.',
      );
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-obsidian text-sage-ink">
      <Navbar activeSection="home" activeRoute="insurance" onNavigateSection={handleNavigateSection} />

      <main className="flex-1">
        {/* Intro Header */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 pt-14 sm:pt-16 pb-10 space-y-8">
          <div className="max-w-3xl space-y-4">
            <h1 className="font-serif text-3xl sm:text-4xl lg:text-[2.65rem] font-medium text-sage-ink leading-[1.15]">
              Understand Your Insurance. Know What You&apos;re Covered For.
            </h1>
            <p className="text-sm sm:text-base text-sage-support leading-relaxed max-w-2xl">
              Ask insurance questions or upload your policy to understand its benefits, costs,
              exclusions and important conditions.
            </p>
          </div>

          {/* Mode Switcher */}
          <div
            role="tablist"
            aria-label="Insurance analysis sections"
            className="inline-flex flex-wrap gap-2 p-1.5 rounded-xl bg-charcoal border border-charcoal-line"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'general'}
              onClick={() => setActiveTab('general')}
              className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs sm:text-sm font-medium transition-colors ${
                activeTab === 'general'
                  ? 'bg-olive text-obsidian font-semibold'
                  : 'text-sage-support hover:text-sage-ink'
              }`}
            >
              <HelpCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>General Insurance Questions</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'policy'}
              onClick={() => setActiveTab('policy')}
              className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs sm:text-sm font-medium transition-colors ${
                activeTab === 'policy'
                  ? 'bg-olive text-obsidian font-semibold'
                  : 'text-sage-support hover:text-sage-ink'
              }`}
            >
              <FileUp className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Upload &amp; Check Your Policy PDF</span>
            </button>
          </div>
        </section>

        {/* Active Workspace */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 pt-2 pb-20 space-y-8">
          {activeTab === 'general' ? (
            <GeneralInsurancePanel activePolicy={uploadedPolicy?.policy ?? null} />
          ) : (
            <div className="space-y-8">
              <PolicyUploadPanel
                onPolicyUploaded={handlePolicyUploaded}
                onDeletePolicy={uploadedPolicy ? handleDeletePolicy : undefined}
                deleting={deleting}
                activePolicyName={uploadedPolicy?.policy.policy_name}
                deletedNotice={deletedNotice}
              />

              {analyzing && (
                <div className="surface-panel p-6 flex items-center gap-3 text-sm text-sage-support">
                  <Spinner className="h-5 w-5" />
                  <span>Building your 11-section policy summary from the uploaded PDF…</span>
                </div>
              )}

              {analyzeError && (
                <div
                  role="alert"
                  className="rounded-xl border border-danger-border bg-danger-bg px-4 py-3 text-xs sm:text-sm text-danger-text flex items-start gap-2.5"
                >
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>{analyzeError}</span>
                </div>
              )}

              {uploadedPolicy && (
                <PolicySuitabilityPanel
                  policyId={uploadedPolicy.policy.policy_id}
                  policyName={uploadedPolicy.policy.policy_name}
                />
              )}

              {report && uploadedPolicy && (
                <PolicyReportPanel
                  report={report}
                  analyzing={analyzing}
                  onRetryAnalyze={() => runAnalysis(uploadedPolicy.policy.policy_id)}
                />
              )}
            </div>
          )}
        </section>
      </main>

      <Footer onNavigateSection={handleNavigateSection} />
    </div>
  );
}
