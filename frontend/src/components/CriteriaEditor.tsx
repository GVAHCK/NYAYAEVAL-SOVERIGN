/**
 * CriteriaEditor — Editable criteria table with validation.
 */

import React, { useCallback, useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { apiRequest } from "../api/client";
import type { Criterion, CriterionRequest, CriterionType } from "../types";

const CRITERION_TYPES: CriterionType[] = [
  "NUMERIC_GTE", "NUMERIC_LTE", "NUMERIC_RANGE", "BOOLEAN",
  "DATE_AFTER", "DATE_WITHIN", "CATEGORICAL", "TEXT_PRESENCE",
];

const NUMERIC_TYPES: CriterionType[] = ["NUMERIC_GTE", "NUMERIC_LTE", "NUMERIC_RANGE"];

interface CriteriaEditorProps {
  tenderId: string;
  initialCriteria: Criterion[];
  onLocked?: () => void;
}

interface EditableCriterion extends CriterionRequest {
  _key: string;
  _dirty: boolean;
}

export const CriteriaEditor: React.FC<CriteriaEditorProps> = ({
  tenderId, initialCriteria, onLocked,
}) => {
  const [criteria, setCriteria] = useState<EditableCriterion[]>([]);
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    setCriteria(
      initialCriteria.map((c) => ({
        _key: c.id,
        _dirty: false,
        text: c.text,
        type: c.type,
        comparator: c.comparator,
        threshold_value: c.threshold_value,
        threshold_unit: c.threshold_unit,
        mandatory: c.mandatory,
      }))
    );
  }, [initialCriteria]);

  // Warn on navigate-away with unsaved changes
  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => {
      if (hasChanges) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [hasChanges]);

  const updateCriterion = useCallback(
    (key: string, field: string, value: unknown) => {
      setCriteria((prev) =>
        prev.map((c) =>
          c._key === key ? { ...c, [field]: value, _dirty: true } : c
        )
      );
      setHasChanges(true);
    },
    []
  );

  const addRow = useCallback(() => {
    setCriteria((prev) => [
      ...prev,
      {
        _key: `new-${Date.now()}`,
        _dirty: true,
        text: "",
        type: "BOOLEAN",
        comparator: null,
        threshold_value: null,
        threshold_unit: null,
        mandatory: true,
      },
    ]);
    setHasChanges(true);
  }, []);

  const deleteRow = useCallback((key: string) => {
    setCriteria((prev) => prev.filter((c) => c._key !== key));
    setHasChanges(true);
  }, []);

  const moveRow = useCallback((index: number, direction: -1 | 1) => {
    setCriteria((prev) => {
      const next = [...prev];
      const targetIndex = index + direction;
      if (targetIndex < 0 || targetIndex >= next.length) return prev;
      [next[index], next[targetIndex]] = [next[targetIndex], next[index]];
      return next;
    });
    setHasChanges(true);
  }, []);

  const saveMutation = useMutation({
    mutationFn: () =>
      apiRequest<Criterion[]>({
        method: "PUT",
        url: `/tenders/${tenderId}/criteria`,
        data: {
          criteria: criteria.map(({ _key, _dirty, ...rest }) => rest),
        },
      }),
    onSuccess: () => {
      setHasChanges(false);
      if (onLocked) onLocked();
    },
  });

  const isValid = criteria.every((c) => {
    if (!c.text.trim()) return false;
    if (!c.type) return false;
    if (NUMERIC_TYPES.includes(c.type) && c.threshold_value === null) return false;
    return true;
  });

  return (
    <div className="criteria-editor">
      <h2>Edit Eligibility Criteria</h2>

      <table className="editor-table" aria-label="Criteria editor">
        <thead>
          <tr>
            <th>Order</th>
            <th>Criterion Text</th>
            <th>Type</th>
            <th>Threshold</th>
            <th>Unit</th>
            <th>Mandatory</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {criteria.map((c, i) => (
            <tr key={c._key} className={c._dirty ? "row-dirty" : ""}>
              <td className="order-cell">
                <button
                  onClick={() => moveRow(i, -1)} disabled={i === 0}
                  aria-label="Move up" className="btn-icon"
                >↑</button>
                <button
                  onClick={() => moveRow(i, 1)} disabled={i === criteria.length - 1}
                  aria-label="Move down" className="btn-icon"
                >↓</button>
              </td>
              <td>
                <textarea
                  value={c.text}
                  onChange={(e) => updateCriterion(c._key, "text", e.target.value)}
                  rows={2}
                  aria-label="Criterion text"
                  className={!c.text.trim() ? "input-error" : ""}
                />
              </td>
              <td>
                <select
                  value={c.type}
                  onChange={(e) => updateCriterion(c._key, "type", e.target.value)}
                  aria-label="Criterion type"
                >
                  {CRITERION_TYPES.map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </td>
              <td>
                <input
                  type="number"
                  value={c.threshold_value ?? ""}
                  onChange={(e) =>
                    updateCriterion(c._key, "threshold_value",
                      e.target.value ? parseFloat(e.target.value) : null)
                  }
                  aria-label="Threshold value"
                  className={
                    NUMERIC_TYPES.includes(c.type) && c.threshold_value === null
                      ? "input-error" : ""
                  }
                />
              </td>
              <td>
                <input
                  type="text"
                  value={c.threshold_unit ?? ""}
                  onChange={(e) =>
                    updateCriterion(c._key, "threshold_unit", e.target.value || null)
                  }
                  aria-label="Threshold unit"
                  placeholder="INR / years / %"
                />
              </td>
              <td>
                <input
                  type="checkbox"
                  checked={c.mandatory}
                  onChange={(e) => updateCriterion(c._key, "mandatory", e.target.checked)}
                  aria-label="Mandatory criterion"
                />
              </td>
              <td>
                <button
                  onClick={() => deleteRow(c._key)}
                  className="btn-danger btn-icon"
                  aria-label="Delete criterion"
                >✕</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="editor-actions">
        <button onClick={addRow} className="btn-secondary" aria-label="Add new criterion">
          + Add Criterion
        </button>

        <button
          onClick={() => saveMutation.mutate()}
          disabled={!isValid || !hasChanges || saveMutation.isPending}
          className="btn-primary"
          aria-label="Lock criteria and start evaluation"
        >
          {saveMutation.isPending ? "Saving..." : "Lock & Start Evaluation"}
        </button>
      </div>

      {saveMutation.isError && (
        <div className="error-banner" role="alert">
          Failed to save: {(saveMutation.error as Error).message}
        </div>
      )}
    </div>
  );
};

export default CriteriaEditor;
