import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { FileText, Hand, FileCheck, X, Check } from "lucide-react";
import StepRow from "../components/StepRow";

const STEPS = [
  { key: "parser",   label: "Agent 1 — Parser",     pendingMsg: "Waiting to start",                  runningMsg: "Extracting text from documents…",      doneMsg: "Text extraction completed" },
  { key: "checker",  label: "Agent 2 — Checker",    pendingMsg: "Waiting for Agent 1",               runningMsg: "Running gate and completeness checks…", doneMsg: "Gate passed" },
  { key: "semantic", label: "Agent 3 — Semantic",   pendingMsg: "Waiting for Agent 2",               runningMsg: "Comparing ambiguous fields…",           doneMsg: "Semantic comparison completed" },
  { key: "hitl",     label: "HITL checkpoint",      pendingMsg: "Waiting for Agent 3",               runningMsg: "Waiting for your review",               doneMsg: "Approved" },
  { key: "report",   label: "Agent 4 — Report",     pendingMsg: "Waiting for approval",              runningMsg: "Writing MT799 notice…",                 doneMsg: "Report ready" },
];

function getStepStatus(stepKey, runStatus) {
  const order = ["parser", "checker", "semantic", "hitl", "report"];
  const stepIndex = order.indexOf(stepKey);
  const currentIndex = order.indexOf(runStatus);

  if (runStatus === "done") return "done";
  if (stepIndex < currentIndex) return "done";
  if (stepIndex === currentIndex) return "running";
  return "pending";
}

function getStepMessage(step, status, runData) {
  if (status === "done") {
    if (step.key === "checker" && runData?.issues?.length > 0) {
      return `Gate passed · ${runData.issues.length} issue${runData.issues.length > 1 ? "s" : ""} found`;
    }
    if (step.key === "hitl") {
      return runData?.hitl_decision === "approved" ? "Approved" : "Rejected";
    }
    return step.doneMsg;
  }
  if (status === "running") return step.runningMsg;
  return step.pendingMsg;
}

function IssueRow({ issue }) {
  return (
    <div className="flex gap-2.5 items-start px-3.5 py-3 border-b border-slate-100 last:border-0">
      <div className="w-1.5 h-1.5 rounded-full bg-blue-600 mt-1.5 flex-shrink-0" />
      <div>
        <p className="text-sm text-slate-700">{issue.message}</p>
        <p className="text-xs text-slate-400 mt-0.5">
          {issue.citation && <span>{issue.citation} · </span>}
          {issue.kind}
        </p>
      </div>
    </div>
  );
}

function HitlPanel({ issues, runId, onDecision }) {
  const [loading, setLoading] = useState(false);

  async function submitDecision(decision) {
    setLoading(true);
    try {
      await fetch(`http://localhost:8000/runs/${runId}/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision }),
      });
      onDecision(decision);
    } catch (err) {
      console.log(err);
      alert("Something went wrong submitting your decision");
      setLoading(false);
    }
  }

  return (
    <div className="border-2 border-blue-600 rounded-xl overflow-hidden">
      <div className="flex items-center gap-2 px-4 py-3 border-b border-blue-100 bg-blue-50">
        <Hand size={16} className="text-blue-600" />
        <p className="text-sm font-medium text-slate-700">Review required</p>
      </div>
      <div className="px-4 py-3">
        <p className="text-sm text-slate-500 mb-3">
          Review the {issues.length} issue{issues.length > 1 ? "s" : ""} found before the report is written.
        </p>
        {issues.map((issue, i) => (
          <IssueRow key={i} issue={issue} />
        ))}
      </div>
      <div className="flex gap-2 px-4 py-3 border-t border-slate-100">
        <button
          onClick={() => submitDecision("approved")}
          disabled={loading}
          className="flex items-center gap-1.5 bg-blue-600 text-white rounded-lg px-4 py-2 text-sm font-medium"
        >
          <Check size={14} />
          Approve
        </button>
        <button
          onClick={() => submitDecision("rejected")}
          disabled={loading}
          className="flex items-center gap-1.5 border border-slate-300 text-slate-700 rounded-lg px-4 py-2 text-sm font-medium"
        >
          <X size={14} />
          Reject
        </button>
      </div>
    </div>
  );
}

function ReportPanel({ report }) {
  return (
    <div className="border border-slate-200 rounded-xl overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100 bg-slate-50">
        <p className="text-sm font-medium text-slate-700">Final report</p>
        <button className="text-xs text-blue-600 font-medium">Download MT799</button>
      </div>
      <div className="px-4 py-3">
        <pre className="text-xs text-slate-600 whitespace-pre-wrap font-mono leading-relaxed">
          {report?.content || "Report content unavailable"}
        </pre>
      </div>
    </div>
  );
}

function RunPage() {
  const { runId } = useParams();
  const [runData, setRunData] = useState(null);
  const [hitlDone, setHitlDone] = useState(false);

  useEffect(() => {
    if (!runId) return;

    const poll = setInterval(async () => {
      try {
        const res = await fetch(`http://localhost:8000/runs/${runId}`);
        const data = await res.json();
        setRunData(data);

        // stop polling when fully done or blocked
        if (data.status === "done" || data.status === "rejected" || data.status === "blocked") {
          clearInterval(poll);
        }
      } catch (err) {
        console.log(err);
      }
    }, 2000);

    return () => clearInterval(poll);
  }, [runId]);

  const runStatus = runData?.status || "parser";
  const issues = runData?.issues || [];
  const showHitl = runStatus === "hitl" && !hitlDone;
  const showReport = runStatus === "done" && runData?.report;

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">

      <div className="lg:w-[30%] bg-blue-600 px-5 py-8 flex flex-col">
        <div className="flex items-center gap-2 mb-1">
          <div className="w-7 h-7 rounded-lg bg-white flex items-center justify-center text-blue-600 text-xs font-medium">
            DC
          </div>
          <span className="text-base font-medium text-white">Document Copilot</span>
        </div>
        <p className="text-xs text-blue-200 mb-7">
          Run #{runId?.slice(0, 6) || "—"} · {runData?.doc_count || 8} documents
        </p>

        <div className="flex flex-col gap-0.5">
          {STEPS.map((step, i) => {
            const status = getStepStatus(step.key, runStatus);
            const message = getStepMessage(step, status, runData);
            return (
              <div key={step.key}>
                <StepRow step={step} status={status} message={message} />
                {i < STEPS.length - 1 && (
                  <div
                    className="w-px h-2 ml-5"
                    style={{ background: status === "pending" ? "rgba(147,197,253,0.3)" : "#3B82F6" }}
                  />
                )}
              </div>
            );
          })}
        </div>

        <p className="text-xs text-blue-200 mt-auto pt-6">
          PDF documents only · up to 8 files per check
        </p>
      </div>

      <div className="flex-1 bg-white px-6 py-8 flex flex-col gap-4 overflow-y-auto">
        <div>
          <h2 className="text-base font-medium text-slate-700 mb-0.5">Run status</h2>
          <p className="text-sm text-slate-500">
            {runStatus === "hitl"
              ? "Review the issues found before the report is written."
              : runStatus === "done"
              ? "Run complete. Download the report below."
              : runStatus === "rejected"
              ? "Run rejected at the checkpoint."
              : runStatus === "blocked"
              ? "Run stopped — LC terms sheet incomplete."
              : "Results appear below as each agent completes."}
          </p>
        </div>

        {issues.length > 0 && (
          <div className="border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-2.5 border-b border-slate-100 bg-slate-50">
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">
                Issues found — {issues.length}
              </p>
            </div>
            {issues.map((issue, i) => (
              <IssueRow key={i} issue={issue} />
            ))}
          </div>
        )}

        {showHitl && (
          <HitlPanel
            issues={issues}
            runId={runId}
            onDecision={(d) => {
              setHitlDone(true);
              setRunData((prev) => ({ ...prev, hitl_decision: d }));
            }}
          />
        )}

        {!showHitl && !showReport && runStatus !== "done" && (
          <div className="border border-dashed border-slate-200 rounded-xl p-5 text-center opacity-60">
            <FileCheck size={22} className="text-slate-400 mx-auto mb-2" />
            <p className="text-sm text-slate-600">HITL checkpoint</p>
            <p className="text-xs text-slate-400 mt-0.5">Review panel appears once Agent 3 completes</p>
          </div>
        )}

        {!showReport && (
          <div className="border border-dashed border-slate-200 rounded-xl p-5 text-center opacity-50">
            <FileCheck size={22} className="text-slate-400 mx-auto mb-2" />
            <p className="text-sm text-slate-600">Final report</p>
            <p className="text-xs text-slate-400 mt-0.5">Appears here once you approve the checkpoint</p>
          </div>
        )}

        {showReport && <ReportPanel report={runData.report} />}
      </div>

    </div>
  );
}

export default RunPage;