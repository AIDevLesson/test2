import { describe, expect, it } from "vitest";

import type { InventionInput } from "./cases";
import {
  buildQualityRisks,
  decimalContractError,
  fieldMetadataFromPath,
  hasMeaningfulInput,
  isDecimalText,
  requiredFieldStatuses,
  structureIsRequired,
} from "./inventionForm";

const emptyInputs: InventionInput = {
  invention_title: null,
  invention_type: null,
  technical_field: null,
  invention_idea: null,
  problem: null,
  solution: null,
  inventive_features: [],
  structure: null,
  background: null,
  synthesis_route: null,
  expected_effects: null,
  performance_data: [],
};

describe("guided invention form rules", () => {
  it("requires a representative structure only for structure-led invention types", () => {
    expect(structureIsRequired("new_compound")).toBe(true);
    expect(structureIsRequired("substituent_scope")).toBe(true);
    expect(structureIsRequired("composition")).toBe(false);
    expect(structureIsRequired("performance_improvement")).toBe(false);
    expect(structureIsRequired(null)).toBe(false);

    const compoundStatuses = requiredFieldStatuses({
      ...emptyInputs,
      invention_type: "new_compound",
    });
    expect(compoundStatuses).toHaveLength(7);
    expect(compoundStatuses.at(-1)).toMatchObject({
      key: "representative_smiles",
      complete: false,
    });

    const compositionStatuses = requiredFieldStatuses({
      ...emptyInputs,
      invention_type: "composition",
    });
    expect(compositionStatuses).toHaveLength(6);
    expect(
      compositionStatuses.some(({ key }) => key === "representative_smiles"),
    ).toBe(false);
  });

  it("maps backend field paths to the Korean guided field", () => {
    expect(fieldMetadataFromPath("/inputs/problem")).toMatchObject({
      label: "해결하려는 기술적 과제",
      step: 1,
    });
    expect(
      fieldMetadataFromPath("/inputs/representative_smiles"),
    ).toMatchObject({ label: "대표 구조 SMILES", step: 2 });
    expect(
      fieldMetadataFromPath("/inputs/inventive_features")?.description,
    ).toContain("29개까지");
    expect(
      fieldMetadataFromPath("/inputs/representative_smiles")?.description,
    ).toContain("청구항 근거 골격에서는 제외");
    expect(fieldMetadataFromPath("/unknown")).toBeUndefined();
  });

  it("accepts finite decimal syntax and rejects prose or incomplete values", () => {
    for (const value of ["12", "-12.3", "+.5", "1e-3", "12."]) {
      expect(isDecimalText(value), value).toBe(true);
    }
    for (const value of ["", ".", "1,000", "약 12", "Infinity", "1e"]) {
      expect(isDecimalText(value), value).toBe(false);
    }
    expect(decimalContractError("12.3")).toBeUndefined();
    expect(decimalContractError(`1${"0".repeat(40)}`)).toContain("40자리");
    expect(decimalContractError(`0.${"1".repeat(21)}`)).toContain("20자리");
    expect(decimalContractError("1e-20")).toBeUndefined();
    expect(decimalContractError("1e-21")).toContain("20자리");
  });

  it("detects meaningful input and surfaces non-fabrication quality risks", () => {
    expect(hasMeaningfulInput(emptyInputs)).toBe(false);
    expect(
      hasMeaningfulInput({ ...emptyInputs, invention_title: "  OLED 발명  " }),
    ).toBe(true);

    const risks = buildQualityRisks({
      ...emptyInputs,
      invention_type: "composition",
      invention_title: "조성물 발명",
      background: "확인된 배경",
      synthesis_route: "확인된 제조 절차",
      expected_effects: "정성적 효과가 예상됨",
      inventive_features: ["두 호스트 조합", " 두 호스트 조합 "],
      performance_data: [
        {
          metric: "efficiency",
          value: "12.3",
          unit: "%",
        },
      ],
    });
    expect(risks.map(({ id }) => id)).toEqual([
      "duplicate-features",
      "performance-context",
    ]);
  });
});
