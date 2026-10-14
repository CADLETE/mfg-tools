import { z } from 'zod';

export const LocaleSchema = z.enum(['en', 'de']);
export type Locale = z.infer<typeof LocaleSchema>;

export const LocalizedSchema = z.object({ en: z.string(), de: z.string() });
export type Localized = z.infer<typeof LocalizedSchema>;

export const ScalarSchema = z.union([z.string(), z.number(), z.boolean()]);
export type Scalar = z.infer<typeof ScalarSchema>;

/** What a field can hold: one scalar, a list (multiselect), or nothing yet. */
export const AnswerSchema = z.union([ScalarSchema, z.array(ScalarSchema), z.null()]);
export type Answer = z.infer<typeof AnswerSchema>;

/** A rule on another field's value: `in` = value is one of the list, `gte`/`lte` = numeric bound. */
export const ConditionSchema = z.object({
  field: z.string(),
  in: z.array(ScalarSchema).optional(),
  gte: z.number().optional(),
  lte: z.number().optional(),
});
export type Condition = z.infer<typeof ConditionSchema>;

export const OptionSchema = z.object({
  value: ScalarSchema,
  label: LocalizedSchema.optional(),
  /** Shorter label for the narrow essentials panel, so a row fits on one line. */
  short: LocalizedSchema.optional(),
  /** Short second line under the label (picture tiles). */
  note: LocalizedSchema.optional(),
  /** Colour square for colour and finish chips, or "none". */
  swatch: z.string().optional(),
  /** Shown under a "More" chip instead of in the first row. */
  more: z.boolean().optional(),
  /** Shown disabled with "Ask us": no supplier covers it yet, so it cannot be chosen. */
  askUs: z.boolean().optional(),
  requires: z.array(ConditionSchema).optional(),
  supplierIds: z.array(z.string()).optional(),
  /** The tick-box in the supplier capability form this option maps to, as "FAB-055: ENIG (immersion gold)". Checked when the catalogue is generated. */
  xl: z.string().optional(),
  /** Not a capability (for example "No" or "None"): it exists so the flow works, so it has no form link. */
  logical: z.boolean().optional(),
});
export type Option = z.infer<typeof OptionSchema>;

export const FieldKindSchema = z.enum(['select', 'number', 'text', 'multiselect']);

export const CatalogueFieldSchema = z.object({
  id: z.string(),
  order: z.number().int(),
  group: z.string(),
  kind: FieldKindSchema,
  label: LocalizedSchema,
  help: LocalizedSchema,
  /** Shorter label for the narrow essentials panel so the row stays on one line. */
  short: LocalizedSchema.optional(),
  /** Supplier capability form question IDs (FAB-001 ...) that decide whether a supplier can do this. */
  supplierIds: z.array(z.string().regex(/^(FAB|LT|ADD)-\d{3}$/)),
  suggested: AnswerSchema.optional(),
  options: z.array(OptionSchema).optional(),
  /** Option lists that depend on another field (PCBWay: thickness depends on material). */
  optionsBy: z
    .object({ field: z.string(), map: z.record(z.string(), z.array(ScalarSchema)) })
    .optional(),
  visibleWhen: z.array(ConditionSchema).optional(),
  unit: z.string().optional(),
  min: z.number().optional(),
  max: z.number().optional(),
  step: z.number().optional(),
  maxLength: z.number().int().optional(),
  presets: z.array(z.number()).optional(),
  /** An empty answer is valid (still has to be confirmed). */
  allowEmpty: z.boolean().optional(),
  /** Some option lists reuse a general form answer (for example one thickness list for every material) and need supplier confirmation. */
  provisionalOptions: z.boolean().optional(),
  /** "range": the answer is a number the supplier form bounds with min/max questions (size, quantity). Otherwise options link to form tick-boxes. */
  basis: z.enum(['range']).optional(),
  /** Shown greyed out (not hidden) while its visibleWhen rule is false, like inner copper on a 2-layer board. */
  showDisabled: z.boolean().optional(),
  /** No supplier-form ID applies (project info, delivery preferences). */
  informational: z.boolean().optional(),
});
export type CatalogueField = z.infer<typeof CatalogueFieldSchema>;

export const CatalogueSchema = z.object({
  version: z.number().int(),
  source: z.string(),
  groups: z.array(z.object({ id: z.string(), label: LocalizedSchema })),
  fields: z.array(CatalogueFieldSchema),
  /** What other portals show but the supplier form does not ask. Not offered to customers until suppliers are asked. */
  notInForm: z.array(z.object({ item: z.string(), seenOn: z.string(), why: z.string() })).optional(),
});
export type Catalogue = z.infer<typeof CatalogueSchema>;

/** Where a value came from. */
export const FieldSourceSchema = z.enum([
  'jobfile',
  'gerber_x2',
  'filename',
  'gerber_geometry',
  'drill_file',
  'fab_notes_ai',
  'default',
  'customer',
]);
export type FieldSource = z.infer<typeof FieldSourceSchema>;

/** How sure the system was when it proposed the value: green / yellow / red. */
export const FieldStatusSchema = z.enum(['detected', 'check', 'needed']);
export type FieldStatus = z.infer<typeof FieldStatusSchema>;

export const ConfirmationSchema = z.object({
  by: z.literal('customer'),
  at: z.string().datetime(),
  /** field = clicked Confirm, bulk = "Confirm detected", edit = customer typed or picked the value, standard = "Use standard options" on a card. */
  how: z.enum(['field', 'bulk', 'edit', 'standard']),
});
export type Confirmation = z.infer<typeof ConfirmationSchema>;

export const FieldValueSchema = z.object({
  value: AnswerSchema,
  source: FieldSourceSchema,
  evidence: z.string().nullish(),
  status: FieldStatusSchema,
  suggested: AnswerSchema.optional(),
  confirmed: ConfirmationSchema.nullable(),
});
export type FieldValue = z.infer<typeof FieldValueSchema>;

export const SpecStateSchema = z.record(z.string(), FieldValueSchema);
export type SpecState = z.infer<typeof SpecStateSchema>;

/** What the analysis service proposes for one field. Anything missing is red. */
export const ProposalSchema = z.object({
  value: AnswerSchema,
  source: FieldSourceSchema,
  evidence: z.string().nullish(),
  status: FieldStatusSchema,
});
export type Proposal = z.infer<typeof ProposalSchema>;

/** Raw measurements from the package. Advisory only; the confirmed spec is authoritative. */
export const DesignFactsSchema = z.object({
  copperLayerCount: z.number().int().nullable(),
  boardSizeMm: z.object({ x: z.number(), y: z.number() }).nullable(),
  minDrillMm: z.number().nullable(),
});
export type DesignFacts = z.infer<typeof DesignFactsSchema>;

export const SnapshotFieldSchema = z.object({
  id: z.string(),
  value: AnswerSchema,
  source: FieldSourceSchema,
  evidence: z.string().nullish(),
  status: FieldStatusSchema,
  confirmed: ConfirmationSchema,
});

/** The locked, versioned spec that quotes and production use. */
export const BoardSpecSnapshotSchema = z.object({
  schemaVersion: z.literal(1),
  catalogueVersion: z.number().int(),
  createdAt: z.string().datetime(),
  sessionId: z.string(),
  fields: z.array(SnapshotFieldSchema),
  finalConfirmation: z.object({ at: z.string().datetime(), text: z.string() }),
});
export type BoardSpecSnapshot = z.infer<typeof BoardSpecSnapshotSchema>;

export const FINAL_CONFIRMATION_TEXT =
  'I confirm these are the exact specifications I want for my PCB.';

/* ---------- API shapes (mirrored by services/analysis/app/models.py) ---------- */

export const LayerInfoSchema = z.object({
  id: z.string(),
  name: z.string(),
  original: z.string(),
  kind: z.enum(['gerber', 'excellon', 'jobfile', 'model3d', 'other']),
  role: z.string().nullable(),
  use: z.string().nullable(),
  side: z.string().nullable(),
  via: z.enum(['x2', 'filename', 'manual', 'none']),
  svgUrl: z.string().nullable(),
  color: z.string().nullable(),
  notes: z.array(z.string()),
});
export type LayerInfo = z.infer<typeof LayerInfoSchema>;

/** A STEP model found in the upload. The browser downloads it from `url` and draws it in the 3D view. */
export const Model3DSchema = z.object({ name: z.string(), original: z.string(), size: z.number(), url: z.string() });
export type Model3D = z.infer<typeof Model3DSchema>;

export const ConflictSchema = z.object({
  fieldId: z.string(),
  customerValue: AnswerSchema,
  detectedValue: z.string(),
  message: z.string(),
});
export type ConflictInfo = z.infer<typeof ConflictSchema>;

export const GateReportSchema = z.object({
  total: z.number().int(),
  confirmed: z.number().int(),
  remaining: z.array(z.string()),
  counts: z.object({ detected: z.number().int(), check: z.number().int(), needed: z.number().int() }),
});

export const ProjectSchema = z.object({ name: z.string(), notes: z.string() });
export type Project = z.infer<typeof ProjectSchema>;

export const SessionViewSchema = z.object({
  id: z.string(),
  createdAt: z.string(),
  layers: z.array(LayerInfoSchema),
  facts: DesignFactsSchema,
  notes: z.array(z.string()),
  state: SpecStateSchema,
  visible: z.array(z.string()),
  gate: GateReportSchema,
  conflicts: z.array(ConflictSchema),
  boardBox: z.array(z.number()).nullable(),
  hasFiles: z.boolean(),
  model3d: Model3DSchema.nullable(),
  project: ProjectSchema,
  finalized: z.boolean(),
});
export type SessionView = z.infer<typeof SessionViewSchema>;

export const ApiErrorSchema = z.object({ error: z.string(), message: z.string() });
export type ApiErrorBody = z.infer<typeof ApiErrorSchema>;

export const SampleSchema = z.object({
  id: z.string(),
  name: z.string(),
  description: z.string(),
  licence: z.string(),
  source: z.string(),
  /** One line for the picker, for example "6 layers · FPGA · 664 holes". */
  tag: z.string().optional(),
  layers: z.number().int().optional(),
});
export type Sample = z.infer<typeof SampleSchema>;

export const AppConfigSchema = z.object({
  maxUploadMb: z.number(),
  maxFiles: z.number(),
  acceptedFiles: z.string(),
  catalogueVersion: z.number(),
  locales: z.array(z.string()),
});
export type AppConfig = z.infer<typeof AppConfigSchema>;

/** Shape of GET /api/sessions/:id/board, used by the 3D view. Millimetres, Gerber coordinates (Y up). */
export const BoardGeometrySchema = z.object({
  box: z.array(z.number()).nullable(),
  loops: z.array(z.object({ points: z.array(z.tuple([z.number(), z.number()])), closed: z.boolean(), hole: z.boolean() })),
  /** [x, y, diameter, plated] for a round hole, [x1, y1, diameter, plated, x2, y2] for a slot. */
  holes: z.array(z.array(z.number())),
});
export type BoardGeometry = z.infer<typeof BoardGeometrySchema>;
