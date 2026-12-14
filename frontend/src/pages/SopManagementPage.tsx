import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "../validation/zodResolver";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookPlus,
  Database,
  Download,
  GitBranch,
  Lock,
  Plus,
  RefreshCw,
  Save,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import {
  addSopReference,
  approveSop,
  archiveSop,
  createSop,
  createSopVersion,
  deleteSopReference,
  exportSopPdf,
  getSopVersionDetail,
  getSopVersionHistory,
  listAllSopVersions,
  publishSop,
  submitSopForReview,
  updateSopVersionSections,
} from "../api/sops";
import {
  getRagErrors,
  getRagStatus,
  listRagJobs,
  rebuildRagIndex,
  triggerRagIndex,
  verifyRagIntegrity,
} from "../api/rag";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, getErrorMessage } from "../utils/format";
import { getSopStatusMeta } from "../utils/status";
import {
  sopCreateSchema,
  sopReferenceSchema,
  sopVersionBranchSchema,
  type SOPCreateFormValues,
  type SOPReferenceFormValues,
  type SOPVersionBranchFormValues,
} from "../validation/sop";
import { STANDARD_SOP_SECTIONS, type SOPSectionData } from "../types/sop";

function normalizeSopSections(sections: SOPSectionData[]): SOPSectionData[] {
  const byNum = new Map(sections.map((s) => [s.section_number, s]));
  return STANDARD_SOP_SECTIONS.map((title, idx) => {
    const num = idx + 1;
    const existing = byNum.get(num);
    return {
      section_number: num,
      title: existing?.title ?? title,
      content: existing?.content ?? "",
    };
  });
}

export function SopManagementPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [selectedSopCode, setSelectedSopCode] = useState<string>("");
  const [selectedVersionId, setSelectedVersionId] = useState<string>("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [showBranchForm, setShowBranchForm] = useState(false);
  const [lifecycleComment, setLifecycleComment] = useState("");
  const [editedSections, setEditedSections] = useState<{
    versionId: string;
    sections: SOPSectionData[];
  } | null>(null);
  const [feedback, setFeedback] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  const allSopsQuery = useQuery({
    queryKey: ["sops", "all-versions"],
    queryFn: listAllSopVersions,
  });

  const ragStatusQuery = useQuery({
    queryKey: ["rag", "status"],
    queryFn: getRagStatus,
  });

  const ragJobsQuery = useQuery({
    queryKey: ["rag", "jobs"],
    queryFn: () => listRagJobs(10),
  });

  const ragErrorsQuery = useQuery({
    queryKey: ["rag", "errors"],
    queryFn: getRagErrors,
  });

  const ragVerifyQuery = useQuery({
    queryKey: ["rag", "verify"],
    queryFn: verifyRagIntegrity,
    enabled: false,
  });

  const allSops = allSopsQuery.data?.items ?? [];
  const effectiveSopCode = selectedSopCode || allSops[0]?.sop_code || "";

  const sopHistoryQuery = useQuery({
    queryKey: ["sops", "history", effectiveSopCode],
    queryFn: () => getSopVersionHistory(effectiveSopCode),
    enabled: Boolean(effectiveSopCode),
  });

  const historyVersions = sopHistoryQuery.data?.versions ?? [];
  const effectiveVersionId = historyVersions.some((v) => v.id === selectedVersionId)
    ? selectedVersionId
    : (historyVersions[historyVersions.length - 1]?.id ?? "");

  const versionDetailQuery = useQuery({
    queryKey: ["sop-version", effectiveVersionId],
    queryFn: () => getSopVersionDetail(effectiveVersionId),
    enabled: Boolean(effectiveVersionId),
  });

  const activeVersion = versionDetailQuery.data;
  const activeSections = activeVersion
    ? editedSections?.versionId === activeVersion.id
      ? editedSections.sections
      : normalizeSopSections(activeVersion.sections)
    : [];

  const createSopForm = useForm<SOPCreateFormValues>({
    resolver: zodResolver(sopCreateSchema),
    defaultValues: { sop_code: "", title: "", owner_department: "" },
  });

  const branchForm = useForm<SOPVersionBranchFormValues>({
    resolver: zodResolver(sopVersionBranchSchema),
    defaultValues: { version_number: "", effective_date: "", review_date: "", change_summary: "" },
  });

  const referenceForm = useForm<SOPReferenceFormValues>({
    resolver: zodResolver(sopReferenceSchema),
    defaultValues: {
      title: "",
      publisher: "",
      publication_date: "",
      url: "",
      exact_location: "",
    },
  });

  const refreshSopData = () => {
    void queryClient.invalidateQueries({ queryKey: ["sops"] });
    void queryClient.invalidateQueries({ queryKey: ["sop-version"] });
    void queryClient.invalidateQueries({ queryKey: ["rag"] });
  };

  const createSopMutation = useMutation({
    mutationFn: (values: SOPCreateFormValues) => createSop(values),
    onSuccess: (created) => {
      setShowCreateForm(false);
      createSopForm.reset();
      setSelectedSopCode(created.sop_code);
      setSelectedVersionId(created.id);
      setFeedback({
        tone: "success",
        text: `Controlled SOP ${created.sop_code} created in Draft (v${created.version_number}).`,
      });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const saveSectionsMutation = useMutation({
    mutationFn: () => updateSopVersionSections(effectiveVersionId, activeSections),
    onSuccess: () => {
      setEditedSections(null);
      setFeedback({ tone: "success", text: "14-section SOP draft content saved." });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const branchMutation = useMutation({
    mutationFn: (values: SOPVersionBranchFormValues) =>
      createSopVersion(effectiveSopCode, {
        version_number: values.version_number,
        effective_date: values.effective_date || null,
        review_date: values.review_date || null,
        change_summary: values.change_summary || null,
        sections: activeSections,
        references: [],
      }),
    onSuccess: (created) => {
      setShowBranchForm(false);
      branchForm.reset();
      setEditedSections(null);
      setSelectedVersionId(created.id);
      setFeedback({
        tone: "success",
        text: `Created new Draft v${created.version_number}; prior published version remains immutable.`,
      });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const addRefMutation = useMutation({
    mutationFn: (values: SOPReferenceFormValues) =>
      addSopReference(effectiveVersionId, {
        title: values.title,
        publisher: values.publisher,
        publication_date: values.publication_date || null,
        url: values.url || null,
        exact_location: values.exact_location,
      }),
    onSuccess: () => {
      referenceForm.reset();
      setFeedback({ tone: "success", text: "SOP citation reference added." });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const deleteRefMutation = useMutation({
    mutationFn: (refId: string) => deleteSopReference(refId),
    onSuccess: () => {
      setFeedback({ tone: "success", text: "SOP reference removed." });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const lifecycleMutation = useMutation({
    mutationFn: async (action: "review" | "approve" | "return_draft" | "publish" | "archive") => {
      const comment = lifecycleComment.trim() || `Administrator ${action} transition`;
      if (action === "review") return submitSopForReview(effectiveSopCode, comment);
      if (action === "approve") return approveSop(effectiveSopCode, "approved", comment);
      if (action === "return_draft") return approveSop(effectiveSopCode, "draft", comment);
      if (action === "publish") return publishSop(effectiveSopCode, comment);
      return archiveSop(effectiveSopCode, comment);
    },
    onSuccess: (updated) => {
      setLifecycleComment("");
      setSelectedVersionId(updated.id);
      setFeedback({
        tone: "success",
        text: `SOP ${updated.sop_code} v${updated.version_number} transitioned to '${getSopStatusMeta(updated.status).label}'.`,
      });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const ragIndexMutation = useMutation({
    mutationFn: (mode: "index" | "rebuild") =>
      mode === "rebuild" ? rebuildRagIndex() : triggerRagIndex(),
    onSuccess: (job) => {
      setFeedback({
        tone: "success",
        text: `RAG ${job.job_type} completed (${job.chunk_count} active chunks indexed).`,
      });
      refreshSopData();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const handleExportPdf = async () => {
    if (!effectiveSopCode) return;
    try {
      const blob = await exportSopPdf(effectiveSopCode, effectiveVersionId || undefined);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${effectiveSopCode}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setFeedback({ tone: "error", text: getErrorMessage(err) });
    }
  };

  if (user?.role !== "administrator") {
    return (
      <AlertBanner variant="error" title="Administrator Access Required">
        SOP authoring, lifecycle approvals, publication, and RAG indexing are strictly
        restricted to Administrators.
      </AlertBanner>
    );
  }

  const isEditableDraft = activeVersion?.status === "draft";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            SOP Management & RAG Indexing
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Author 14-section controlled SOPs, enforce Draft → Review → Approved →
            Published → Archived governance, and manage published-only FAISS indexing.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowCreateForm((v) => !v)}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          <BookPlus className="h-4 w-4" />
          <span>New SOP</span>
        </button>
      </div>

      {feedback && <AlertBanner variant={feedback.tone}>{feedback.text}</AlertBanner>}

      {showCreateForm && (
        <Card title="Register New Controlled SOP">
          <form
            onSubmit={createSopForm.handleSubmit((vals) => createSopMutation.mutate(vals))}
            className="grid gap-4 sm:grid-cols-3"
          >
            <div>
              <label htmlFor="sop-create-code" className="block text-xs font-medium text-slate-700">
                SOP Code (e.g., MW-001)
              </label>
              <input
                id="sop-create-code"
                type="text"
                {...createSopForm.register("sop_code")}
                placeholder="MW-001"
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {createSopForm.formState.errors.sop_code && (
                <p className="mt-1 text-xs text-rose-600">
                  {createSopForm.formState.errors.sop_code.message}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="sop-create-title" className="block text-xs font-medium text-slate-700">
                Title
              </label>
              <input
                id="sop-create-title"
                type="text"
                {...createSopForm.register("title")}
                placeholder="Crisis Escalation Coordination SOP"
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {createSopForm.formState.errors.title && (
                <p className="mt-1 text-xs text-rose-600">
                  {createSopForm.formState.errors.title.message}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="sop-create-dept" className="block text-xs font-medium text-slate-700">
                Owner Department
              </label>
              <input
                id="sop-create-dept"
                type="text"
                {...createSopForm.register("owner_department")}
                placeholder="Wellness Operations"
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {createSopForm.formState.errors.owner_department && (
                <p className="mt-1 text-xs text-rose-600">
                  {createSopForm.formState.errors.owner_department.message}
                </p>
              )}
            </div>
            <div className="flex gap-2 sm:col-span-3">
              <button
                type="submit"
                disabled={createSopMutation.isPending}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white"
              >
                Create Controlled SOP
              </button>
              <button
                type="button"
                onClick={() => setShowCreateForm(false)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700"
              >
                Cancel
              </button>
            </div>
          </form>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* SOP List */}
        <Card title="Controlled SOP Library" className="lg:col-span-1">
          {allSopsQuery.isLoading ? (
            <LoadingState label="Loading SOPs..." />
          ) : allSops.length === 0 ? (
            <EmptyState
              title="No SOPs Created"
              description="Create a synthetic SOP using New SOP to begin authoring."
            />
          ) : (
            <ul className="space-y-2">
              {allSops.map((sop) => {
                const latest = sop.versions[sop.versions.length - 1];
                const meta = latest ? getSopStatusMeta(latest.status) : null;
                const active = sop.sop_code === effectiveSopCode;
                return (
                  <li key={sop.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedSopCode(sop.sop_code);
                        setSelectedVersionId("");
                        setFeedback(null);
                      }}
                      className={`w-full rounded-lg border p-3 text-left text-sm transition-colors ${
                        active
                          ? "border-slate-900 bg-slate-900 text-white"
                          : "border-slate-200 bg-white hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-semibold">
                          {sop.sop_code}
                        </span>
                        {meta && <StatusBadge label={meta.label} tone={meta.tone} />}
                      </div>
                      <p className="mt-1 font-medium">{sop.title}</p>
                      <p className="mt-0.5 text-xs opacity-75">
                        {sop.owner_department} · {sop.versions.length} version(s)
                      </p>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        {/* Version Editor & Lifecycle */}
        <div className="space-y-6 lg:col-span-2">
          {!effectiveSopCode || !activeVersion ? (
            <EmptyState
              title="Select an SOP"
              description="Choose a controlled SOP from the library to inspect or edit versions."
            />
          ) : (
            <>
              <Card
                title={`${activeVersion.sop_code} — ${activeVersion.title}`}
                subtitle={`Version ${activeVersion.version_number} · Department: ${activeVersion.owner_department} · RAG: ${activeVersion.rag_index_status}`}
                actions={
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge
                      label={getSopStatusMeta(activeVersion.status).label}
                      tone={getSopStatusMeta(activeVersion.status).tone}
                    />
                    <button
                      type="button"
                      onClick={() => void handleExportPdf()}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Download className="h-3.5 w-3.5" />
                      <span>Export PDF</span>
                    </button>
                  </div>
                }
              >
                {/* Version Selector */}
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="flex items-center gap-2">
                    <label
                      htmlFor="sop-version-select"
                      className="text-xs font-semibold text-slate-700"
                    >
                      Version History:
                    </label>
                    <select
                      id="sop-version-select"
                      value={effectiveVersionId}
                      onChange={(e) => setSelectedVersionId(e.target.value)}
                      className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs"
                    >
                      {(sopHistoryQuery.data?.versions ?? []).map((ver) => (
                        <option key={ver.id} value={ver.id}>
                          v{ver.version_number} ({ver.status})
                        </option>
                      ))}
                    </select>
                  </div>

                  {activeVersion.status === "published" && (
                    <button
                      type="button"
                      onClick={() => setShowBranchForm((v) => !v)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      <GitBranch className="h-3.5 w-3.5" />
                      <span>Branch New Draft Version</span>
                    </button>
                  )}
                </div>

                {!isEditableDraft && (
                  <AlertBanner variant="info" className="mb-4">
                    <div className="flex items-center gap-2">
                      <Lock className="h-4 w-4 shrink-0" />
                      <span>
                        Version <strong>v{activeVersion.version_number}</strong> is{" "}
                        <strong>{activeVersion.status}</strong> and immutable. Published
                        and archived versions cannot be edited directly; branch a new draft
                        version to propose changes.
                      </span>
                    </div>
                  </AlertBanner>
                )}

                {showBranchForm && (
                  <form
                    onSubmit={branchForm.handleSubmit((vals) => branchMutation.mutate(vals))}
                    className="mb-5 grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 sm:grid-cols-2"
                  >
                    <div>
                      <label htmlFor="sop-branch-version" className="block text-xs font-medium text-slate-700">
                        New Version Number *
                      </label>
                      <input
                        id="sop-branch-version"
                        type="text"
                        {...branchForm.register("version_number")}
                        placeholder="2.0"
                        className="mt-1 block w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label htmlFor="sop-branch-summary" className="block text-xs font-medium text-slate-700">
                        Change Summary
                      </label>
                      <input
                        id="sop-branch-summary"
                        type="text"
                        {...branchForm.register("change_summary")}
                        placeholder="Clarify escalation coordination steps"
                        className="mt-1 block w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div className="flex gap-2 sm:col-span-2">
                      <button
                        type="submit"
                        disabled={branchMutation.isPending}
                        className="rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        Create New Draft Version
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowBranchForm(false)}
                        className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}

                {/* Lifecycle controls */}
                <div className="mb-6 rounded-lg border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Lifecycle Governance Actions
                  </h3>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <input
                      id="sop-lifecycle-comment"
                      aria-label="Audit comment for lifecycle transition"
                      type="text"
                      value={lifecycleComment}
                      onChange={(e) => setLifecycleComment(e.target.value)}
                      placeholder="Audit comment for lifecycle transition..."
                      className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    {activeVersion.status === "draft" && (
                      <button
                        type="button"
                        onClick={() => lifecycleMutation.mutate("review")}
                        className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
                      >
                        Submit for Review
                      </button>
                    )}
                    {activeVersion.status === "review" && (
                      <>
                        <button
                          type="button"
                          onClick={() => lifecycleMutation.mutate("approve")}
                          className="rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800"
                        >
                          Approve Version
                        </button>
                        <button
                          type="button"
                          onClick={() => lifecycleMutation.mutate("return_draft")}
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                        >
                          Return to Draft
                        </button>
                      </>
                    )}
                    {activeVersion.status === "approved" && (
                      <button
                        type="button"
                        onClick={() => lifecycleMutation.mutate("publish")}
                        className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                      >
                        Publish Version
                      </button>
                    )}
                    {activeVersion.status === "published" && (
                      <button
                        type="button"
                        onClick={() => lifecycleMutation.mutate("archive")}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        Archive SOP
                      </button>
                    )}
                  </div>
                </div>

                {/* 14 Structured Sections */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-slate-900">
                      14-Section Structured SOP Editor
                    </h3>
                    {isEditableDraft && (
                      <button
                        type="button"
                        onClick={() => saveSectionsMutation.mutate()}
                        disabled={saveSectionsMutation.isPending}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                      >
                        <Save className="h-3.5 w-3.5" />
                        <span>
                          {saveSectionsMutation.isPending
                            ? "Saving Sections..."
                            : "Save All 14 Sections"}
                        </span>
                      </button>
                    )}
                  </div>

                  {activeSections.map((sec, idx) => (
                    <div
                      key={sec.section_number}
                      className="rounded-lg border border-slate-200 p-3"
                    >
                      <label
                        htmlFor={`sop-sec-${sec.section_number}`}
                        className="block text-xs font-semibold text-slate-800"
                      >
                        {sec.section_number}. {sec.title}
                      </label>
                      <textarea
                        id={`sop-sec-${sec.section_number}`}
                        rows={2}
                        disabled={!isEditableDraft}
                        value={sec.content}
                        onChange={(e) => {
                          const next = [...activeSections];
                          next[idx] = { ...next[idx], content: e.target.value };
                          setEditedSections({ versionId: activeVersion.id, sections: next });
                        }}
                        className="mt-1.5 block w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs disabled:bg-slate-50"
                      />
                    </div>
                  ))}
                </div>

                {/* References */}
                <div className="mt-6 border-t border-slate-200 pt-5">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Authoritative References ({activeVersion.references.length})
                  </h3>
                  <ul className="mt-2 space-y-2">
                    {activeVersion.references.map((ref) => (
                      <li
                        key={ref.id}
                        className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                      >
                        <div>
                          <p className="font-semibold text-slate-900">{ref.title}</p>
                          <p className="text-slate-600">
                            {ref.publisher} · Location: {ref.exact_location}
                          </p>
                        </div>
                        {isEditableDraft && (
                          <button
                            type="button"
                            onClick={() => deleteRefMutation.mutate(ref.id)}
                            aria-label={`Delete reference ${ref.title}`}
                            className="rounded p-1 text-rose-600 hover:bg-rose-50"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>

                  {isEditableDraft && (
                    <form
                      onSubmit={referenceForm.handleSubmit((vals) =>
                        addRefMutation.mutate(vals)
                      )}
                      className="mt-3 grid gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-3"
                    >
                      <input
                        aria-label="Reference Title"
                        type="text"
                        placeholder="Reference Title *"
                        {...referenceForm.register("title")}
                        className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                      />
                      <input
                        aria-label="Reference Publisher"
                        type="text"
                        placeholder="Publisher *"
                        {...referenceForm.register("publisher")}
                        className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                      />
                      <input
                        aria-label="Exact Page or Clause"
                        type="text"
                        placeholder="Exact Page / Clause *"
                        {...referenceForm.register("exact_location")}
                        className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                      />
                      <button
                        type="submit"
                        disabled={addRefMutation.isPending}
                        className="inline-flex items-center justify-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white sm:col-span-3 sm:w-fit"
                      >
                        <Plus className="h-3.5 w-3.5" />
                        <span>Add Reference</span>
                      </button>
                    </form>
                  )}
                </div>

                {/* Approval Log */}
                <div className="mt-6 border-t border-slate-200 pt-5">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Lifecycle Audit Log
                  </h3>
                  {activeVersion.approvals.length === 0 ? (
                    <p className="mt-1 text-xs text-slate-500">
                      No transitions recorded yet for this version.
                    </p>
                  ) : (
                    <ul className="mt-2 space-y-1.5 text-xs">
                      {activeVersion.approvals.map((app) => (
                        <li
                          key={app.id}
                          className="rounded border border-slate-200 bg-slate-50 px-3 py-2"
                        >
                          <span className="font-semibold">
                            {app.from_status} → {app.to_status}
                          </span>{" "}
                          ({app.decision}) by {app.actor_email ?? "Administrator"} on{" "}
                          {formatDateTime(app.decided_at)} — {app.comment}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </Card>
            </>
          )}

          {/* RAG Index Console */}
          <Card
            title="RAG Published-Only FAISS Index Administration"
            subtitle="Index only active published SOP versions; drafts and archived versions are excluded"
            actions={
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => ragIndexMutation.mutate("index")}
                  disabled={ragIndexMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white"
                >
                  <Database className="h-3.5 w-3.5" />
                  <span>Index Published SOPs</span>
                </button>
                <button
                  type="button"
                  onClick={() => ragIndexMutation.mutate("rebuild")}
                  disabled={ragIndexMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  <span>Rebuild Index</span>
                </button>
                <button
                  type="button"
                  onClick={() => void ragVerifyQuery.refetch()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  <span>Verify Integrity</span>
                </button>
              </div>
            }
          >
            {ragStatusQuery.data ? (
              <div className="space-y-4 text-xs">
                <dl className="grid gap-3 sm:grid-cols-4">
                  <div className="rounded-lg border border-slate-200 p-3">
                    <dt className="text-slate-500">Index Available</dt>
                    <dd className="mt-0.5 font-semibold text-slate-900">
                      {ragStatusQuery.data.index_available ? "Yes" : "No"}
                    </dd>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-3">
                    <dt className="text-slate-500">Active Chunks</dt>
                    <dd className="mt-0.5 font-semibold text-slate-900">
                      {ragStatusQuery.data.active_chunk_count}
                    </dd>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-3">
                    <dt className="text-slate-500">Published Versions</dt>
                    <dd className="mt-0.5 font-semibold text-slate-900">
                      {ragStatusQuery.data.published_version_count}
                    </dd>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-3">
                    <dt className="text-slate-500">Embedding Model</dt>
                    <dd className="mt-0.5 truncate font-semibold text-slate-900">
                      {ragStatusQuery.data.embedding_model} (
                      {ragStatusQuery.data.embedding_dimension}d)
                    </dd>
                  </div>
                </dl>

                {ragVerifyQuery.data && (
                  <AlertBanner
                    variant={ragVerifyQuery.data.healthy ? "success" : "warning"}
                    title={`Integrity Check: ${ragVerifyQuery.data.healthy ? "Healthy" : "Issues Detected"}`}
                  >
                    FAISS vectors: {ragVerifyQuery.data.faiss_vector_count} · Manifest
                    chunks: {ragVerifyQuery.data.manifest_chunk_count} · DB active chunks:{" "}
                    {ragVerifyQuery.data.db_active_chunk_count}
                    {ragVerifyQuery.data.issues.length > 0 &&
                      ` — ${ragVerifyQuery.data.issues.join("; ")}`}
                  </AlertBanner>
                )}

                {ragErrorsQuery.data &&
                  (ragErrorsQuery.data.failed_jobs.length > 0 ||
                    ragErrorsQuery.data.failed_versions.length > 0) && (
                    <AlertBanner variant="error" title="RAG Indexing Errors">
                      {ragErrorsQuery.data.failed_jobs.length} failed job(s),{" "}
                      {ragErrorsQuery.data.failed_versions.length} failed version(s).
                    </AlertBanner>
                  )}

                {ragJobsQuery.data && ragJobsQuery.data.length > 0 && (
                  <div>
                    <h4 className="mb-1.5 font-semibold text-slate-700">
                      Recent Indexing Jobs
                    </h4>
                    <ul className="space-y-1">
                      {ragJobsQuery.data.slice(0, 5).map((job) => (
                        <li
                          key={job.id}
                          className="flex flex-wrap items-center justify-between rounded border border-slate-200 px-3 py-1.5"
                        >
                          <span>
                            <strong>{job.job_type}</strong> · {job.status} ·{" "}
                            {job.chunk_count} chunks
                          </span>
                          <span className="text-slate-500">
                            {formatDateTime(job.started_at)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <LoadingState label="Loading RAG index status..." />
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
