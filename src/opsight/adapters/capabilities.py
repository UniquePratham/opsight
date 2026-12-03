"""Model capability declarations.

A capability is a claim about what an adapter can actually do, and every claim here is
verified against the provider's own SDK or API rather than inferred from marketing. The
distinction matters for scientific validity: a model that scores four options against an
image without receiving the question is measuring *option discrimination*, not
question-conditioned visual reasoning, and the two must never be pooled into one accuracy
figure.

The ``input_mode`` field is the load-bearing one. It travels with every prediction, so a
report can always answer "what did this model actually receive?" without consulting the
adapter source.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..schemas import ExperimentKind, InputMode

__all__ = [
    "ExperimentKind",
    "InputMode",
    "ModelCapabilities",
    "MIRAGE_DECISION",
    "MIRAGE_OCR",
    "MIRAGE_PERCEPTION",
    "OPENAI_COMPATIBLE",
    "GEMINI",
    "MOCK",
    "capabilities_for",
]


class ModelCapabilities(BaseModel):
    """What an adapter can do, verified against its SDK or API.

    Every field is a claim the adapter must be able to defend. ``verified_against`` records
    the evidence: the SDK method, the API documentation, or the probe that established it.
    """

    model_config = ConfigDict(frozen=True)

    model_id: str
    provider: str
    display_name: str = ""

    # -- input capabilities ---------------------------------------------------
    supports_image_input: bool = False
    supports_question_conditioning: bool = False
    supports_options: bool = False
    supports_structured_output: bool = False

    # -- perception capabilities ----------------------------------------------
    supports_ocr: bool = False
    supports_object_extraction: bool = False
    supports_spatial_reasoning: bool = False

    # -- experiment shape -----------------------------------------------------
    input_mode: InputMode = InputMode.NOT_RUN
    experiment_kind: ExperimentKind = ExperimentKind.VISUAL_REASONING
    supported_tasks: list[str] = Field(default_factory=list)

    # -- provenance -----------------------------------------------------------
    verified_against: str = ""
    """Where the capability claim comes from: an SDK method, a doc URL, or a probe."""
    notes: str = ""

    @model_validator(mode="after")
    def _coherent(self) -> "ModelCapabilities":
        """Reject a declaration that contradicts itself.

        A model cannot be question-conditioned without accepting an image and options, and a
        question-conditioned experiment cannot be declared as an OCR experiment. Catching
        this at construction makes an incoherent claim unrepresentable rather than a bug
        that surfaces as a strange number in a report.
        """
        if self.supports_question_conditioning and not self.supports_image_input:
            raise ValueError("question conditioning requires image input")
        if self.supports_question_conditioning and not self.supports_options:
            raise ValueError("question conditioning requires option support")
        if self.input_mode is InputMode.QUESTION_CONDITIONED and not self.supports_question_conditioning:
            raise ValueError("input_mode is question_conditioned but the model does not support it")
        if self.experiment_kind is ExperimentKind.VISUAL_REASONING and not self.supports_question_conditioning:
            raise ValueError(
                "a visual_reasoning experiment requires question conditioning; "
                "declare option_discrimination, perception or ocr instead"
            )
        return self

    @property
    def is_comparable_with(self) -> ExperimentKind:
        """The experiment kind another model must share to be directly comparable."""
        return self.experiment_kind

    def as_dict(self) -> dict:
        return {
            "model_id": self.model_id,
            "provider": self.provider,
            "display_name": self.display_name,
            "supports_image_input": self.supports_image_input,
            "supports_question_conditioning": self.supports_question_conditioning,
            "supports_options": self.supports_options,
            "supports_structured_output": self.supports_structured_output,
            "supports_ocr": self.supports_ocr,
            "supports_object_extraction": self.supports_object_extraction,
            "supports_spatial_reasoning": self.supports_spatial_reasoning,
            "input_mode": self.input_mode.value,
            "experiment_kind": self.experiment_kind.value,
            "supported_tasks": list(self.supported_tasks),
            "verified_against": self.verified_against,
            "notes": self.notes,
        }


# --------------------------------------------------------------------------------------
# Declarations for the adapters in this repository
# --------------------------------------------------------------------------------------
MIRAGE_DECISION = ModelCapabilities(
    model_id="Cactus-Compute/mirage",
    provider="mirage",
    display_name="Mirage (decision form)",
    supports_image_input=True,
    supports_question_conditioning=False,
    supports_options=True,
    supports_structured_output=True,
    supports_ocr=True,
    supports_object_extraction=True,
    supports_spatial_reasoning=False,
    input_mode=InputMode.CONSTRAINED_DECISION,
    experiment_kind=ExperimentKind.OPTION_DISCRIMINATION,
    supported_tasks=["multiple_choice"],
    verified_against=(
        "Probed against cactus-compute 4.3.1 on 2026-12-03. "
        "Mirage.describe(image, sections=['text'], question=<q>) returns output byte-identical "
        "to describe(image, sections=['text']) — the same holds for prompt=<q>. "
        "Mirage.extract(image, {'answer': {'enum': [...]}}, question=<q>) is likewise identical "
        "to the call without the question. The signature is "
        "describe(image, *, options, language, keywords, width, height, **settings) and "
        "extract(image, form, **options); **settings is forwarded to the native layer as JSON, "
        "but no setting conditions the output on a question. "
        "The decision form returns {'form': {'answer': {'value', 'probabilities'}}} where "
        "'-' is the abstain sentinel."
    ),
    notes=(
        "Scores the four options against the image and returns a probability per option. "
        "This measures option discrimination, not question-conditioned reasoning. "
        "The question text cannot be supplied: passing it changes nothing."
    ),
)

MIRAGE_OCR = ModelCapabilities(
    model_id="Cactus-Compute/mirage",
    provider="mirage",
    display_name="Mirage (OCR)",
    supports_image_input=True,
    supports_question_conditioning=False,
    supports_options=False,
    supports_structured_output=True,
    supports_ocr=True,
    supports_object_extraction=True,
    supports_spatial_reasoning=False,
    input_mode=InputMode.OCR_ONLY,
    experiment_kind=ExperimentKind.OCR,
    supported_tasks=["multiple_choice"],
    verified_against=(
        "Probed against cactus-compute 4.3.1 on 2026-12-03. "
        "describe(image, sections=['text']) returns 32 OCR items of the form "
        "{'string', 'bbox': [x0, y0, x1, y1] in 0-1000 space, 'score'}. "
        "No question argument exists and passing question= or prompt= leaves the output "
        "byte-identical."
    ),
    notes=(
        "Text recognition only. It can succeed only when exactly one option appears in the "
        "image, which on a dashboard showing every identifier is rare. Never pooled with "
        "reasoning accuracy."
    ),
)

MIRAGE_PERCEPTION = ModelCapabilities(
    model_id="Cactus-Compute/mirage",
    provider="mirage",
    display_name="Mirage (structured perception)",
    supports_image_input=True,
    supports_question_conditioning=False,
    supports_options=False,
    supports_structured_output=True,
    supports_ocr=True,
    supports_object_extraction=True,
    supports_spatial_reasoning=True,
    input_mode=InputMode.PERCEPTION_ONLY,
    experiment_kind=ExperimentKind.PERCEPTION,
    supported_tasks=["extraction"],
    verified_against=(
        "cactus.Mirage.describe(image, sections=['scene', 'objects', 'text', 'relations']) "
        "returns a structured record with boxes and relations."
    ),
    notes=(
        "Measures whether the model can extract identifiers, readings, alarms and relations "
        "from the image. Scored against the scenario's own values, not against a question."
    ),
)

OPENAI_COMPATIBLE = ModelCapabilities(
    model_id="openai-compatible",
    provider="openai_compatible",
    display_name="OpenAI-compatible vision endpoint",
    supports_image_input=True,
    supports_question_conditioning=True,
    supports_options=True,
    supports_structured_output=True,
    supports_ocr=False,
    supports_object_extraction=False,
    supports_spatial_reasoning=True,
    input_mode=InputMode.QUESTION_CONDITIONED,
    experiment_kind=ExperimentKind.VISUAL_REASONING,
    supported_tasks=["multiple_choice"],
    verified_against=(
        "POST /chat/completions with image_url content parts and a JSON response format. "
        "The question and options are supplied in the user message."
    ),
    notes="Receives the image, the question and the options. This is the comparable mode.",
)

GEMINI = ModelCapabilities(
    model_id="gemini",
    provider="gemini",
    display_name="Gemini multimodal",
    supports_image_input=True,
    supports_question_conditioning=True,
    supports_options=True,
    supports_structured_output=True,
    supports_ocr=False,
    supports_object_extraction=False,
    supports_spatial_reasoning=True,
    input_mode=InputMode.QUESTION_CONDITIONED,
    experiment_kind=ExperimentKind.VISUAL_REASONING,
    supported_tasks=["multiple_choice"],
    verified_against=(
        "generateContent with an inline_data image part and a responseSchema. The question "
        "and options are supplied in the text part."
    ),
    notes="Receives the image, the question and the options. This is the comparable mode.",
)

MOCK = ModelCapabilities(
    model_id="mock",
    provider="mock",
    display_name="Deterministic mock",
    supports_image_input=True,
    supports_question_conditioning=True,
    supports_options=True,
    supports_structured_output=True,
    input_mode=InputMode.QUESTION_CONDITIONED,
    experiment_kind=ExperimentKind.VISUAL_REASONING,
    supported_tasks=["multiple_choice"],
    verified_against="Test double. Never used for a reported result.",
    notes="Exercises the harness without a model. Excluded from every published figure.",
)


def capabilities_for(provider: str, mode: str | None = None) -> ModelCapabilities:
    """Look up the declaration for a provider and optional mode."""
    if provider == "mirage":
        if mode == "ocr":
            return MIRAGE_OCR
        if mode == "perception":
            return MIRAGE_PERCEPTION
        return MIRAGE_DECISION
    if provider == "openai_compatible":
        return OPENAI_COMPATIBLE
    if provider == "gemini":
        return GEMINI
    if provider == "mock":
        return MOCK
    raise KeyError(f"no capability declaration for provider {provider!r}")
