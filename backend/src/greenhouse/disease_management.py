"""Structured Disease Management & Solution Knowledge Base for all 16 Crop Profiles.

SCIENTIFIC & REGULATORY GOVERNANCE:
1. Environmental suitability assessed by `risk_engine.py` is NOT confirmed disease
   infection. Field scouting and/or laboratory confirmation is mandatory before
   initiating disease-specific interventions.
2. Chemical management entries describe documented active-ingredient classes and
   FRAC/IRAC resistance-management principles from recognized extension sources
   (IRRI, CIMMYT, CABI, FAO, ICAR/TNAU). Brand names, application doses, tank-mix
   ratios, and spray schedules are deliberately omitted; farmers must follow
   locally registered product labels and certified agricultural extension advisories.
3. Cost indicators use qualitative tiers (`low`, `moderate`, `high`) rather than
   fabricated market prices.
4. No practice or intervention is claimed to guarantee complete disease eradication.
"""

from __future__ import annotations

from typing import Any, Literal

CostCategory = Literal["low", "moderate", "high"]
SolutionTiming = Literal["preventive", "scouting_and_intervention", "curative_support"]

UNCERTAINTY_DISCLOSURE = (
    "Environmental suitability scores indicate weather/microclimate favorability only — "
    "NOT confirmed field infection. Always perform physical crop scouting and confirm symptoms "
    "before initiating targeted treatments. No management practice guarantees complete disease "
    "eradication; effectiveness depends on host susceptibility, pathogen race, timing, and local conditions."
)

CHEMICAL_LABEL_DISCLAIMER = (
    "Use only locally registered active ingredients in strict accordance with official product labels, "
    "waiting periods, personal protective equipment (PPE) rules, and local agricultural extension advisories. "
    "Do not apply fungicides or bactericides solely on the basis of environmental suitability scores without "
    "confirming disease incidence or an extension-recommended action threshold."
)


def _sol(
    *,
    title: str,
    description: str,
    cost_category: CostCategory,
    expected_benefit: str,
    limitations: str,
    timing: SolutionTiming,
    suitable_stages: list[str],
    reference_source: str,
) -> dict[str, Any]:
    return {
        "title": title,
        "description": description,
        "cost_category": cost_category,
        "expected_benefit": expected_benefit,
        "limitations": limitations,
        "timing": timing,
        "suitable_stages": suitable_stages,
        "reference_source": reference_source,
    }


DISEASE_MANAGEMENT_DB: dict[str, dict[str, Any]] = {
    # =========================================================================
    # RICE (Oryza sativa) — 4 Diseases
    # =========================================================================
    "Rice Blast (Magnaporthe oryzae)": {
        "disease": "Rice Blast (Magnaporthe oryzae)",
        "crop": "rice",
        "pathogen": "Magnaporthe oryzae (syn. Pyricularia oryzae) — Ascomycete fungus",
        "overview": (
            "One of the most destructive fungal diseases of rice globally, capable of affecting "
            "leaves (leaf blast), stem nodes (node blast), and panicle necks (neck blast), which "
            "directly impairs grain filling and causes severe yield loss."
        ),
        "favorable_conditions": (
            "Moderate temperatures (20–28 °C), prolonged free leaf wetness (>10 hours from dew, fog, or drizzle), "
            "high relative humidity (≥85–90%), overcast skies, and lush vegetative canopies driven by excess nitrogen."
        ),
        "scouting_symptoms": [
            "Diamond- or spindle-shaped leaf lesions with gray/whitish centers and dark brown-to-reddish borders.",
            "Lesions coalescing to dry out entire leaves under heavy pressure (hopperburn-like leaf scorching).",
            "Dark necrotic lesions encircling the panicle neck ('rotten neck') causing blank or chalky panicles.",
        ],
        "preventive_management": (
            "Use regionally adapted blast-resistant cultivars, plant certified disease-free seed, avoid excessive "
            "or single-dose basal nitrogen top-dressing (split N applications), and maintain continuous shallow "
            "flooding where water management permits."
        ),
        "recommended_approaches": (
            "Combine host resistance and balanced N-K nutrition with regular scouting at tillering through heading. "
            "Avoid drought stress in upland or rainfed bunds, as water-stressed plants are markedly more susceptible to blast."
        ),
        "when_to_investigate": (
            "Inspect 20–25 hills across multiple field zones immediately when suitability reaches Moderate/High "
            "(cool-humid nights with morning dew), especially from active tillering to booting/heading."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Split Nitrogen Application & Potassium Balance",
                    description="Divide nitrogen fertilizer into 3+ split doses synchronized with crop demand instead of heavy early basal loading, and ensure adequate potassium.",
                    cost_category="low",
                    expected_benefit="Reduces overly succulent leaf tissues and high-density canopy microclimates that favor conidial infection.",
                    limitations="Does not stop established epidemics once panicle neck infection has started.",
                    timing="preventive",
                    suitable_stages=["seedling", "tillering", "booting"],
                    reference_source="IRRI Rice Knowledge Bank — Rice Blast Management",
                ),
                _sol(
                    title="Sanitation & Water Depth Management",
                    description="Remove grassy weed hosts on bunds and avoid draining paddy fields prematurely during active vegetative/booting stages.",
                    cost_category="low",
                    expected_benefit="Lowers localized spore inoculum pressure and reduces drought-induced host susceptibility.",
                    limitations="Requires reliable water availability in irrigated/bunded fields.",
                    timing="preventive",
                    suitable_stages=["germination", "seedling", "tillering", "booting"],
                    reference_source="IRRI / FAO Integrated Pest Management for Rice",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Pseudomonas fluorescens / Bacillus subtilis Bio-Protectants",
                    description="Preventive seed treatment or early foliar bio-formulation using antagonistic PGPR strains where locally registered.",
                    cost_category="moderate",
                    expected_benefit="Can induce systemic host defense responses and compete with epiphytic fungal germination under low-to-moderate pressure.",
                    limitations="Efficacy drops significantly under heavy epidemic weather and established neck blast; sensitive to UV and wash-off.",
                    timing="preventive",
                    suitable_stages=["germination", "seedling", "tillering"],
                    reference_source="TNAU Agritech Portal / ICAR-NRRI Biocontrol Advisories",
                ),
                _sol(
                    title="Silicon Amendment (Rice Hull Ash / Calcium Silicate)",
                    description="Incorporate silicon-rich crop residues or mineral silicate in silicon-deficient soils to strengthen epidermal cell walls.",
                    cost_category="moderate",
                    expected_benefit="Physically impedes appressorium penetration into rice leaf epidermal cells.",
                    limitations="Longer-term soil conditioning effect; requires pre-season or early incorporation.",
                    timing="preventive",
                    suitable_stages=["germination", "seedling"],
                    reference_source="IRRI Soil Nutrition & Blast Resistance Compendium",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Blast-Targeted Fungicides (Confirmation & Label Required)",
                    description=(
                        "If field scouting confirms active lesions approaching local extension thresholds (especially at booting/heading to protect the panicle neck), "
                        "extension advisories commonly reference registered melanin-biosynthesis inhibitors (e.g., tricyclazole — FRAC 16), strobilurins (QoI — FRAC 11), or triazoles (DMI — FRAC 3) rotated across FRAC groups. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Helps protect emerging panicles and upper leaves when timed strictly around confirmed pressure and booting/heading.",
                    limitations="Over-reliance on single-site fungicides (especially FRAC 11 QoIs) rapidly selects resistant M. oryzae strains; cannot repair already-necrotic panicles.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "booting", "heading"],
                    reference_source="IRRI Rice Knowledge Bank; FRAC Code List & Local Extension Bulletins",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Race-Specific Resistant Cultivars & Gene Pyramiding",
                    description="Select locally tested rice varieties carrying stacked blast resistance genes (e.g., Pi2, Pi9, Pita) suited to local pathogen races.",
                    cost_category="moderate",
                    expected_benefit="Most reliable primary defense against severe yield-robbing leaf and neck blast.",
                    limitations="Resistance can be overcome over seasons if single-gene cultivars are planted monoculturally over wide regions.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="IRRI Breeding & Rice Blast Compendium; CABI CPC",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Brown Spot (Bipolaris oryzae)": {
        "disease": "Brown Spot (Bipolaris oryzae)",
        "crop": "rice",
        "pathogen": "Bipolaris oryzae (teleomorph Cochliobolus miyabeanus) — Ascomycete fungus",
        "overview": (
            "A seed-borne and foliar fungal disease historically linked to nutrient-deficient or moisture-stressed "
            "rice fields. Infections cause leaf spotting, reduced photosynthetic area, and discolored/shriveled grains."
        ),
        "favorable_conditions": (
            "Warm temperatures (25–30 °C), high humidity (≥80–86%), continuous cloudy/misty conditions, "
            "and soils deficient in potassium, silicon, or nitrogen or experiencing erratic drought/flooding."
        ),
        "scouting_symptoms": [
            "Oval-to-circular dark brown spots on leaves with yellow halos (resembling sesame seeds).",
            "Dark brown to black velvety discoloration on glumes and spikelets near ripening.",
            "Seedling blight or poor stand establishment when infected seed is sown untreated.",
        ],
        "preventive_management": (
            "Use clean, certified seed (hot-water or bio-treated seed), correct soil potassium, silicon, and zinc "
            "deficiencies based on soil tests, and avoid moisture stress."
        ),
        "recommended_approaches": (
            "Because Brown Spot strongly signals crop nutrient/soil stress ('poor-man's disease'), soil fertility "
            "remediation and water stabilization are often more decisive than foliar spraying alone."
        ),
        "when_to_investigate": (
            "Scout seedlings and ripening panicles whenever warm-humid weather coincides with pale/nutrient-stressed "
            "foliage or erratic soil moisture."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Seed Floatation Cleaning & Hot-Water Seed Soak",
                    description="Discard unfilled/floated seeds in brine or clean water and follow validated extension hot-water seed treatment protocols prior to nursery sowing.",
                    cost_category="low",
                    expected_benefit="Reduces primary seed-borne inoculum that causes nursery blight.",
                    limitations="Temperature and duration during hot-water treatment must be controlled carefully to preserve germination.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="IRRI Rice Knowledge Bank — Brown Spot",
                ),
                _sol(
                    title="Soil Potassium & Micronutrient Correction",
                    description="Apply soil-test-guided potassium and zinc supplementation; avoid wide moisture fluctuations.",
                    cost_category="low",
                    expected_benefit="Directly addresses the nutritional vulnerability driving severe Bipolaris oryzae outbreaks.",
                    limitations="Soil nutrient correction takes time and does not immediately erase existing spots.",
                    timing="preventive",
                    suitable_stages=["seedling", "tillering", "booting"],
                    reference_source="IRRI / FAO Nutrient & Disease Interactions in Rice",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Trichoderma viride / Pseudomonas fluorescens Seed Dressing",
                    description="Coat clean seed or dip seedling roots in approved bio-antagonist suspensions prior to transplanting.",
                    cost_category="low",
                    expected_benefit="Suppresses seed-borne colonization during early establishment.",
                    limitations="Standalone biocontrol has limited impact if underlying soil fertility remains poor.",
                    timing="preventive",
                    suitable_stages=["germination", "seedling"],
                    reference_source="ICAR / TNAU Biological Disease Management Bulletins",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Seed-Treatment or Foliar Fungicides (Confirmed Cases Only)",
                    description=(
                        "Where seed infection or severe heading/ripening disease pressure is confirmed by scouting and soil stress alone cannot check spread, "
                        "official extension guides list registered triazoles (FRAC 3), strobilurins (FRAC 11), or multi-site protectants (e.g., mancozeb — FRAC M03). "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Protects flag leaves and developing panicles from late-season glume discoloration.",
                    limitations="Chemical sprays are economically ineffective if potassium/water stress remains uncorrected.",
                    timing="scouting_and_intervention",
                    suitable_stages=["booting", "heading", "ripening"],
                    reference_source="IRRI Rice Knowledge Bank; CABI Crop Protection Compendium",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Soil Fertility Profiling & Tolerant Cultivar Selection",
                    description="Combine laboratory soil testing (K, Si, Zn, pH) with locally recommended Brown Spot-tolerant varieties.",
                    cost_category="moderate",
                    expected_benefit="Provides durable multi-season suppression across marginal or rainfed soils.",
                    limitations="Requires access to soil diagnostics before planting.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="IRRI / ICAR Integrated Crop Management",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Sheath Blight (Rhizoctonia solani)": {
        "disease": "Sheath Blight (Rhizoctonia solani)",
        "crop": "rice",
        "pathogen": "Rhizoctonia solani (AG1-IA) — Basidiomycete soil-borne fungus",
        "overview": (
            "A soil-borne sclerotial fungal disease attacking leaf sheaths near the waterline and advancing upward "
            "toward the flag leaf and panicle under dense, warm, humid canopies, causing lodging and incomplete grain fill."
        ),
        "favorable_conditions": (
            "High temperatures (28–32 °C), extreme canopy humidity (≥85–95%), dense planting, excessive nitrogen, "
            "and floating sclerotia surviving in paddy water or crop stubble."
        ),
        "scouting_symptoms": [
            "Oval or irregular greenish-gray water-soaked lesions on leaf sheaths just above the waterline.",
            "Lesions enlarging with pale/straw-colored centers and distinct brown margins ('rattlesnake skin' banding).",
            "White mycelial strands and brown mustard-seed-like sclerotia clinging to affected sheaths.",
        ],
        "preventive_management": (
            "Adopt wider plant spacing to improve canopy ventilation, skim/remove floating sclerotia during puddling, "
            "balance nitrogen fertilization, and control bund weeds that host R. solani."
        ),
        "recommended_approaches": (
            "Prioritize canopy air-flow and sclerotium sanitation. Inspect basal sheaths from maximum tillering onward; "
            "upward progression toward the flag leaf determines yield risk."
        ),
        "when_to_investigate": (
            "Part rice tillers near the water surface to inspect lower leaf sheaths whenever warm (>27 °C) humid "
            "conditions persist in closed canopies."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Optimized Plant Spacing & Split Nitrogen",
                    description="Avoid overly dense transplanting/seeding and excessive nitrogen top-dressing during active tillering.",
                    cost_category="low",
                    expected_benefit="Reduces canopy relative humidity and tiller-to-tiller hyphal bridging.",
                    limitations="Must be planned before or at transplanting.",
                    timing="preventive",
                    suitable_stages=["seedling", "tillering"],
                    reference_source="IRRI Rice Knowledge Bank — Sheath Blight",
                ),
                _sol(
                    title="Post-Harvest Stubble Management & Sclerotia Skimming",
                    description="Deep-plow or compost infected stubble off-field and skim floating debris from puddled water before transplanting.",
                    cost_category="low",
                    expected_benefit="Reduces carryover sclerotial inoculum between seasons.",
                    limitations="Does not eliminate all soil-borne mycelium in continuous rice-rice systems.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="IRRI / FAO Rice IPM Manual",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Trichoderma harzianum / Bacillus / Pseudomonas Biocontrol",
                    description="Apply locally certified antagonistic Trichoderma or Bacillus strains to soil/nursery or lower sheaths early.",
                    cost_category="moderate",
                    expected_benefit="Antagonizes R. solani mycelia and sclerotia germination in the root/collar zone.",
                    limitations="Requires thorough coverage near the basal sheath; less effective once lesions reach the upper canopy.",
                    timing="preventive",
                    suitable_stages=["tillering", "booting"],
                    reference_source="ICAR-IIRR / TNAU Biocontrol Package for Rice",
                ),
            ],
            "chemical": [
                _sol(
                    title="Targeted Sheath Blight Fungicides (Confirmed Vertical Spread Only)",
                    description=(
                        "If scouting confirms lesions advancing vertically above the lower third of the canopy (extension thresholds typically evaluate % tillers infected at late tillering/booting), "
                        "extension guides reference registered validamycin (FRAC U18), hexaconazole/propiconazole (FRAC 3), or azoxystrobin/fluxapyroxad classes (FRAC 11/7) directed at the basal canopy. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Arrests upward lesion progression to preserve the flag leaf and upper two leaves.",
                    limitations="Dense foliage makes spray penetration to lower sheaths difficult; repeated FRAC 11/7 sprays risk resistance.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "booting", "heading"],
                    reference_source="IRRI Sheath Blight Compendium; FRAC Guidelines",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Moderate Resistance Cultivars & Precision Canopy Scouting",
                    description="Use cultivars with partial sheath blight tolerance (compact upright architecture) combined with targeted threshold scouting before booting.",
                    cost_category="moderate",
                    expected_benefit="Prevents unnecessary sprays while protecting yield potential during reproductive growth.",
                    limitations="Complete genetic immunity to R. solani is rare in commercial cultivars.",
                    timing="preventive",
                    suitable_stages=["germination", "booting"],
                    reference_source="IRRI / CABI Crop Protection Compendium",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Bacterial Leaf Blight (Xanthomonas oryzae)": {
        "disease": "Bacterial Leaf Blight (Xanthomonas oryzae)",
        "crop": "rice",
        "pathogen": "Xanthomonas oryzae pv. oryzae — Gram-negative rod bacterium",
        "overview": (
            "A systemic vascular bacterial disease entering through hydathodes or leaf wounds during wind-driven rain "
            "or transplanting injury. Early 'kresek' infection can wilt entire hills; later leaf blight cuts grain weight."
        ),
        "favorable_conditions": (
            "Warm temperatures (25–34 °C), heavy rainfall, strong winds causing leaf rubbing/wounds, "
            "deep stagnant floodwater, and excessive nitrogen fertilization."
        ),
        "scouting_symptoms": [
            "Water-soaked yellowish stripes starting at leaf tips or margins with wavy yellow borders.",
            "Milky or opaque bacterial ooze droplets on young lesions in humid mornings, drying to yellowish beads.",
            "Kresek phase: sudden wilting and grayish-green rolling of entire young tillers (often confused with stem borer).",
        ],
        "preventive_management": (
            "Use certified resistant varieties, avoid clipping seedling leaf tips before transplanting, manage field drainage "
            "during storms, avoid excess nitrogen, and sanitize tools/bund weeds."
        ),
        "recommended_approaches": (
            "Note that fungal fungicides DO NOT control bacterial blight. Focus on drainage, stopping nitrogen applications "
            "if symptoms appear, and distinguishing kresek from stem-borer injury by squeezing cut stems for bacterial ooze."
        ),
        "when_to_investigate": (
            "Inspect leaves immediately after wind-driven rainstorms, surface wetness spikes, or deep-water submergence."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Stop Nitrogen Top-Dressing & Drain Excess Standing Water",
                    description="Immediately withhold nitrogen fertilizer in affected blocks and drain stagnant floodwater temporarily (where safe for crop stage) to reduce bacterial spread.",
                    cost_category="low",
                    expected_benefit="Slows bacterial multiplication in xylem vessels and stops plant-to-plant water-borne dissemination.",
                    limitations="Cannot reverse already-wilted kresek tillers; drainage must balance weed and drought risks.",
                    timing="scouting_and_intervention",
                    suitable_stages=["seedling", "tillering", "booting"],
                    reference_source="IRRI Rice Knowledge Bank — Bacterial Blight",
                ),
                _sol(
                    title="Avoid Seedling Tip-Clipping & Handling Wounds",
                    description="Handle nursery seedlings gently during uprooting and do not clip leaf tips before transplanting.",
                    cost_category="low",
                    expected_benefit="Eliminates primary entry wounds for Xanthomonas bacteria in flooded paddy water.",
                    limitations="Preventive only; must be practiced at transplanting.",
                    timing="preventive",
                    suitable_stages=["seedling"],
                    reference_source="IRRI / FAO Bacterial Blight Field Guide",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Clean Crop Residue Removal & Botanical/PGPR Support",
                    description="Plow down/compost infected straw and weeds; apply registered Pseudomonas fluorescens sprays in early nursery/vegetative stages where recommended locally.",
                    cost_category="moderate",
                    expected_benefit="Reduces surviving bacterial reservoirs between crops and modestly lowers surface colonization.",
                    limitations="Does not cure systemic xylem infection once established.",
                    timing="preventive",
                    suitable_stages=["germination", "seedling", "tillering"],
                    reference_source="ICAR-NRRI / TNAU Rice Bacterial Blight Advisories",
                ),
            ],
            "chemical": [
                _sol(
                    title="Copper-Based Bactericides Only Where Locally Approved (Never Fungal Fungicides)",
                    description=(
                        "Standard fungicides have zero activity against Xanthomonas oryzae. In confirmed outbreaks where local regulations permit, "
                        "extension advisories sometimes cite registered copper-hydroxide/copper-oxychloride protectants (FRAC M01) strictly as surface protectants; "
                        "antibiotic bactericides are restricted or banned in many jurisdictions due to antimicrobial resistance (AMR) regulations. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="May slow secondary surface spread onto healthy upper leaves after storm damage.",
                    limitations="Ineffective against systemic kresek; overuse of copper or antibiotics raises toxicity and AMR concerns.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "booting"],
                    reference_source="IRRI Rice Knowledge Bank; FAO Antimicrobial Resistance Guidance",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Xa-Gene Resistant Cultivars & Diagnostic Ooze/PCR Confirmation",
                    description="Deploy locally adapted varieties carrying effective resistance genes (e.g., Xa4, xa5, xa13, Xa21) and confirm virulent race via local extension labs.",
                    cost_category="moderate",
                    expected_benefit="Remains the single most reliable, sustainable defense against Bacterial Leaf Blight.",
                    limitations="Pathogen races vary by region; single-gene resistance may break down over time.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="IRRI International Rice Research Notes; CABI CPC",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },

    # =========================================================================
    # WHEAT (Triticum aestivum) — 4 Diseases
    # =========================================================================
    "Yellow Rust / Stripe Rust (Puccinia striiformis)": {
        "disease": "Yellow Rust / Stripe Rust (Puccinia striiformis)",
        "crop": "wheat",
        "pathogen": "Puccinia striiformis f. sp. tritici — Basidiomycete obligate biotrophic rust fungus",
        "overview": (
            "A cool-climate wind-borne rust disease producing linear stripes of bright yellow pustules along leaf veins. "
            "Rapidly spreads across susceptible wheat stands in cool, dewy springs and causes severe shriveling of grain."
        ),
        "favorable_conditions": (
            "Cool ambient temperatures (10–18 °C; sharply slowed above ~25–28 °C), morning dew or free surface moisture "
            "(≥3–6 hours), high relative humidity, and wind dispersal of urediniospores."
        ),
        "scouting_symptoms": [
            "Bright yellow-to-orange spore pustules (uredinia) arranged in narrow parallel stripes between leaf veins.",
            "Yellow powdery dust rubbing off onto fingers or clothing during field walk-throughs.",
            "Early 'hotspots' (foci) 0.5–2 m wide yellowing ahead of surrounding green wheat.",
        ],
        "preventive_management": (
            "Plant diverse cultivars with adult-plant resistance (APR) + seedling resistance genes, eliminate green-bridge "
            "volunteer wheat before sowing, and monitor early regional rust bulletins."
        ),
        "recommended_approaches": (
            "Inspect cool, sheltered low spots and field margins early. Protecting the flag leaf (F) and F-1 leaf "
            "from jointing through grain-fill is the main goal of Stripe Rust IPM."
        ),
        "when_to_investigate": (
            "Walk fields weekly whenever cool nights (8–16 °C) combine with morning dew/wetness from tillering through heading."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Volunteer Wheat ('Green Bridge') Elimination",
                    description="Destroy volunteer wheat and wild grass hosts 2–4 weeks prior to sowing so overwintering/oversummering rust spores cannot survive locally.",
                    cost_category="low",
                    expected_benefit="Delays initial epidemic onset in the newly emerged crop.",
                    limitations="Cannot stop long-distance wind-blown urediniospores arriving from neighboring regions.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Wheat Doctor — Yellow Rust",
                ),
                _sol(
                    title="Targeted Hotspot Scouting",
                    description="Mark and regularly monitor early disease foci before spores spread canopy-wide; avoid walking from infected into clean fields when foliage is wet.",
                    cost_category="low",
                    expected_benefit="Enables timely decision-making before flag leaf infection.",
                    limitations="Diagnostic/monitoring action only; does not directly suppress infection.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "jointing", "heading"],
                    reference_source="FAO Global Rust Reference Center (GRRC) Advisories",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Cultivar Mixtures & Allowed Elemental Sulfur/Bio-Formulations",
                    description="Grow multi-line or cultivar mixtures with complementary rust resistance genes; in certified organic systems check locally approved sulfur or Bacillus bio-protectants.",
                    cost_category="moderate",
                    expected_benefit="Cultivar mixtures physically dilute spore interception and slow epidemic rate.",
                    limitations="Elemental sulfur/biocontrols provide only partial suppression under aggressive Stripe Rust epidemics.",
                    timing="preventive",
                    suitable_stages=["germination", "tillering", "jointing"],
                    reference_source="CIMMYT / Organic Wheat IPM Compendium",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Rust Fungicides (Hotspot/Flag-Leaf Protection Only)",
                    description=(
                        "If scouting confirms active yellow pustule stripes on susceptible varieties before or during flag-leaf emergence (especially if weather remains cool-moist), "
                        "extension programs cite registered DMI triazoles (FRAC 3), SDHIs (FRAC 7), or QoI strobilurins (FRAC 11) in multi-mode mixtures to delay resistance. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Protects the flag leaf and F-1 photosynthetic area critical for grain filling.",
                    limitations="Too late once flag leaf is >30–50% necrotic or crop is past late milk/dough stage; warm dry heat (>28 °C) naturally slows rust.",
                    timing="scouting_and_intervention",
                    suitable_stages=["jointing", "heading", "grain-fill"],
                    reference_source="CIMMYT Wheat Rust Monitoring; FRAC Cereal Rust Guidelines",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Adult-Plant Resistance (APR) Varieties & Race Surveillance",
                    description="Adopt cultivars with durable minor-gene APR (such as Yr18/Lr34 complexes) and submit rust samples to regional surveillance hubs if resistance breaks.",
                    cost_category="moderate",
                    expected_benefit="Provides stable multi-year defense across shifting P. striiformis races.",
                    limitations="APR expresses most strongly after tillering; severe seedling infection may still require vigilance.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT / ICAR-IIWBR Wheat Protection Advisories",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Brown Rust / Leaf Rust (Puccinia triticina)": {
        "disease": "Brown Rust / Leaf Rust (Puccinia triticina)",
        "crop": "wheat",
        "pathogen": "Puccinia triticina — Basidiomycete obligate biotrophic rust fungus",
        "overview": (
            "The most widely distributed wheat rust worldwide. Produces scattered round orange-brown pustules on upper "
            "leaf surfaces, accelerating senescence and cutting kernel weight during heading and grain-fill."
        ),
        "favorable_conditions": (
            "Moderate-warm temperatures (15–25 °C), overnight dew periods (>4–8 hours), high humidity, "
            "and dense crops with excessive nitrogen."
        ),
        "scouting_symptoms": [
            "Small, round-to-oval orange-red/cinnamon-brown pustules scattered randomly (NOT in stripes) on upper leaf surfaces.",
            "Orange dust on hands when brushing foliage; older pustules turning dark brown-black near maturity.",
        ],
        "preventive_management": (
            "Plant Lr-gene resistant wheat varieties, sow on recommended planting dates to escape late warm-humid peaks, "
            "and destroy volunteer wheat bridges."
        ),
        "recommended_approaches": (
            "Distinguish Leaf Rust (scattered orange-brown pustules) from Stripe Rust (linear yellow stripes). "
            "Focus protection on the flag leaf from jointing through early grain-fill."
        ),
        "when_to_investigate": (
            "Scout upper leaves from stem elongation (jointing) through heading when temperatures reach 15–25 °C with overnight dew."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Timely Sowing & Volunteer Destruction",
                    description="Sow within the optimal regional sowing window and remove volunteer wheat prior to emergence.",
                    cost_category="low",
                    expected_benefit="Allows early grain maturation before late-season warm leaf-rust pressure peaks.",
                    limitations="Dependent on seasonal rainfall/field access at sowing time.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Wheat Doctor — Leaf Rust",
                ),
                _sol(
                    title="Balanced Nitrogen Nutrition",
                    description="Avoid excess late nitrogen fertilization that prolongs green canopy succulence under high spore pressure.",
                    cost_category="low",
                    expected_benefit="Reduces canopy humidity and urediniospore infection efficiency.",
                    limitations="Does not halt wind-blown inoculum if cultivars are highly susceptible.",
                    timing="preventive",
                    suitable_stages=["tillering", "jointing"],
                    reference_source="FAO / CIMMYT Cereal Agronomy Manuals",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Genetic Diversity & Multi-Line Blends",
                    description="Use cultivar blends combining distinct Lr resistance profiles across the field.",
                    cost_category="moderate",
                    expected_benefit="Slows secondary spore spread from plant to plant.",
                    limitations="Must meet local grain-quality and uniformity buyer requirements.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CABI / Organic Wheat Research Bulletins",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Triazole/Strobilurin/SDHI Rust Fungicides (Threshold-Based)",
                    description=(
                        "When active leaf rust reaches regional flag-leaf action thresholds on susceptible cultivars between booting and early flowering, "
                        "extension manuals reference registered FRAC 3 (triazoles), FRAC 7 (SDHIs), or FRAC 11 (strobilurins) rotated/co-formulated. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Preserves green flag-leaf area and prevents premature leaf drying during grain filling.",
                    limitations="Unjustified if crop is already in hard dough or if resistant cultivar exhibits only necrotic flecks.",
                    timing="scouting_and_intervention",
                    suitable_stages=["jointing", "heading", "grain-fill"],
                    reference_source="CIMMYT / USDA-ARS Cereal Disease Lab Advisories",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Stacked Lr-Resistance Breeding Varieties",
                    description="Adopt cultivars carrying combinations of durable adult-plant resistance genes (e.g., Lr34, Lr46, Lr67).",
                    cost_category="moderate",
                    expected_benefit="Delivers durable suppression without annual fungicide inputs in most years.",
                    limitations="Availability depends on regional seed systems.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Wheat Improvement Program",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Powdery Mildew (Blumeria graminis)": {
        "disease": "Powdery Mildew (Blumeria graminis)",
        "crop": "wheat",
        "pathogen": "Blumeria graminis f. sp. tritici — Ascomycete obligate ectoparasitic fungus",
        "overview": (
            "An obligate foliar fungus forming characteristic white-to-gray cottony patches on leaves, sheaths, and spikes. "
            "Unlike rusts, conidia can germinate in high humidity WITHOUT prolonged free liquid water, though heavy rain can wash spores away."
        ),
        "favorable_conditions": (
            "Cool-to-mild temperatures (15–22 °C), high humidity (70–95%) without heavy washing rainfall, "
            "shaded/dense stands, and high nitrogen levels."
        ),
        "scouting_symptoms": [
            "Fluffy white powdery patches on upper surfaces of lower leaves and stem sheaths.",
            "Older colonies turning dull gray-brown and speckled with tiny black fruiting bodies (chasmothecia).",
            "Yellowing and premature senescence of shaded lower foliage.",
        ],
        "preventive_management": (
            "Use resistant wheat cultivars, avoid excessive seeding rates and lush nitrogen fertilization, "
            "and plow/incorporate infected stubble after harvest."
        ),
        "recommended_approaches": (
            "Monitor shaded lower stems early during jointing. Note that hot dry conditions (>28–30 °C) and heavy rain "
            "naturally retard colony expansion."
        ),
        "when_to_investigate": (
            "Inspect lower shaded leaves when mild temperatures (15–22 °C) and humid overcast days persist without heavy rain."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Seeding Density & Nitrogen Moderation",
                    description="Follow optimal regional seeding rates and avoid excessive N applications that create dense, shaded microclimates.",
                    cost_category="low",
                    expected_benefit="Improves light penetration and airflow into the lower wheat canopy.",
                    limitations="Does not eliminate infection on highly susceptible varieties under prolonged cloudy cool spells.",
                    timing="preventive",
                    suitable_stages=["germination", "tillering"],
                    reference_source="CIMMYT Wheat Doctor — Powdery Mildew",
                ),
                _sol(
                    title="Post-Harvest Stubble Incorporation",
                    description="Incorporate or rotate away from heavily infected wheat stubble to reduce chasmothecia ascospore carryover.",
                    cost_category="low",
                    expected_benefit="Lowers early-season primary inoculum inside the field.",
                    limitations="Must align with local soil-conservation / zero-till practices; ascospores can still blow from nearby fields.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CABI Crop Protection Compendium",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Approved Wettable Sulfur / Potassium Bicarbonate",
                    description="Where permitted in organic cereal systems, apply registered sulfur or bicarbonate-based contact protectants early on upper canopy leaves.",
                    cost_category="moderate",
                    expected_benefit="Disrupts superficial ectoparasitic mycelium directly on leaf surfaces.",
                    limitations="Contact action only; must be reapplied after rain and avoided during hot temperatures (>30 °C) to prevent phytotoxicity.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "jointing", "heading"],
                    reference_source="OMRI / Organic Wheat Protection Advisories",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Mildew-Active Fungicides (Confirmed Canopy Spread)",
                    description=(
                        "If disease progresses from lower leaves onto upper leaves (F-2 / F-1 / flag leaf) at jointing–heading on susceptible cultivars, "
                        "official advisories list registered specific mildewicides/morpholines (FRAC 5), triazoles (FRAC 3), or quinoxyfen/metrafenone classes (FRAC 13/50) per label rules. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Halts upward colony movement to protect upper leaves and ears.",
                    limitations="B. graminis rapidly develops resistance to FRAC 11 (QoI) and some FRAC 3 fungicides; always rotate FRAC modes.",
                    timing="scouting_and_intervention",
                    suitable_stages=["jointing", "heading"],
                    reference_source="FRAC Powdery Mildew Guidelines; CIMMYT",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Pm-Gene Resistant Cultivars",
                    description="Select varieties carrying effective powdery mildew resistance genes adapted to local populations.",
                    cost_category="moderate",
                    expected_benefit="Eliminates or greatly minimizes need for foliar mildew sprays.",
                    limitations="Single Pm genes can lose effectiveness over several years of widespread planting.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT / European & South Asian Wheat Pathology Bulletins",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Karnal Bunt (Tilletia indica)": {
        "disease": "Karnal Bunt (Tilletia indica)",
        "crop": "wheat",
        "pathogen": "Tilletia indica (syn. Neovossia indica) — Basidiomycete smut/bunt fungus",
        "overview": (
            "A quarantine-significant floral-infecting fungus of wheat. Teliospores in soil germinate during cool-wet "
            "anthesis (heading/flowering), producing airborne sporidia that infect individual developing kernels, replacing "
            "part of the grain with black powdery spores carrying a characteristic fishy odor."
        ),
        "favorable_conditions": (
            "Cool-to-moderate temperatures (18–24 °C), intermittent light rain, cloudy weather, and high humidity "
            "(≥70–80%) specifically during spike emergence (booting to flowering/anthesis)."
        ),
        "scouting_symptoms": [
            "Rarely visible before harvest; infected spikelets may slightly gape open during dough/maturity.",
            "Harvested kernels partially converted into dark black spore masses at the embryo/crease end.",
            "Distinct fishy odor (trimethylamine) from crushed infected grains.",
        ],
        "preventive_management": (
            "CRITICAL: Sow strictly certified Karnal Bunt-free seed; avoid excessive irrigation during heading/flowering; "
            "practice non-host crop rotation (3+ years away from wheat in affected zones); use deep-summer plowing where appropriate."
        ),
        "recommended_approaches": (
            "Because Karnal Bunt infects ONLY during the narrow heading-to-flowering window and cannot be cured after grain set, "
            "management is strictly preventive (clean seed + irrigation timing + crop rotation + targeted heading protection in endemic areas)."
        ),
        "when_to_investigate": (
            "Assess risk closely ONLY at late booting through anthesis when cool-humid/rainy weather occurs; inspect harvested grain lots for bunted kernels."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Avoid Overhead/Excess Irrigation During Heading & Flowering",
                    description="Time irrigation prior to booting and resume cautiously after anthesis so canopy humidity stays lower during the susceptible floral infection window.",
                    cost_category="low",
                    expected_benefit="Reduces teliospore germination and sporidial infection of emerging florets.",
                    limitations="Natural rainfall during heading cannot be controlled by irrigation scheduling.",
                    timing="preventive",
                    suitable_stages=["heading"],
                    reference_source="CIMMYT / ICAR-IIWBR Karnal Bunt Management Bulletin",
                ),
                _sol(
                    title="Certified Disease-Free Seed & Multi-Year Crop Rotation",
                    description="Never save farm seed from bunted fields; rotate out of wheat/triticale for 2–4 years with non-host crops.",
                    cost_category="low",
                    expected_benefit="Prevents introducing teliospores into clean fields and slowly declines soil teliospore viability.",
                    limitations="Teliospores can survive up to 4–5 years in soil.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="USDA-APHIS / FAO / CIMMYT Karnal Bunt Compendium",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Zero-Burn Residue Composting & Soil Organic Matter Enhancement",
                    description="Avoid burning straw (which spreads spores via updrafts) and enhance microbial soil antagonism; use approved Trichoderma seed/soil amendments where validated locally.",
                    cost_category="moderate",
                    expected_benefit="Promotes microbial degradation of surface teliospores and avoids spreading wind-borne spores.",
                    limitations="Cannot guarantee full eradication of deep soil teliospores; floral protection in organic systems relies mainly on sowing date and resistant cultivars.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-IIWBR Karnal Bunt Extension Bulletins",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Boot-to-Heading Fungicides (Endemic Seed-Production Blocks Only)",
                    description=(
                        "In regions where Karnal Bunt is endemic and wet weather coincides with heading/flowering (especially seed-production crops), "
                        "official advisories reference a single precisely timed boot/ear-emergence spray of registered triazole classes (e.g., propiconazole/tebuconazole — FRAC 3). "
                        "Note: Seed treatments kill seed-surface spores ONLY and do NOT protect flowers from soil-borne spores. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Helps shield emerging florets during the brief infection window in high-value seed fields.",
                    limitations="Ineffective if applied after flowering/grain-fill; unnecessary outside endemic zones or if weather is dry during heading.",
                    timing="preventive",
                    suitable_stages=["heading"],
                    reference_source="ICAR-IIWBR / CIMMYT / CABI Karnal Bunt Management",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Resistant Cultivars & Laboratory NaOH Grain Wash Testing",
                    description="Plant Karnal Bunt-tolerant cultivars and test harvested grain samples via standard NaOH wash / microscopic inspection for phytosanitary compliance.",
                    cost_category="moderate",
                    expected_benefit="Ensures seed certification compliance and prevents long-term soil quarantine contamination.",
                    limitations="Requires specialized diagnostic labs for spore count verification.",
                    timing="preventive",
                    suitable_stages=["germination", "harvest"],
                    reference_source="CIMMYT / EPPO Diagnostic Standards for Tilletia indica",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },

    # =========================================================================
    # MAIZE / CORN (Zea mays) — 4 Diseases
    # =========================================================================
    "Northern Corn Leaf Blight (Exserohilum turcicum)": {
        "disease": "Northern Corn Leaf Blight (Exserohilum turcicum)",
        "crop": "maize",
        "pathogen": "Exserohilum turcicum (syn. Setosphaeria turcica) — Ascomycete fungus",
        "overview": (
            "A major foliar blight of maize forming large, long, cigar-shaped gray-green to tan lesions on leaves. "
            "Loss of upper leaf area between tasselling and grain-fill sharply reduces grain yield and increases stalk lodging."
        ),
        "favorable_conditions": (
            "Moderate temperatures (18–27 °C), heavy dew or prolonged surface wetness (>6–18 hours), high relative humidity, "
            "and surface maize residue under continuous maize cultivation."
        ),
        "scouting_symptoms": [
            "Distinctive elongated, elliptical 'cigar-shaped' grayish-green to tan lesions (2.5–15 cm long) parallel to leaf margins.",
            "Lesions starting on lower leaves and progressing upward; dark olive-gray spore velvety growth under humid conditions.",
        ],
        "preventive_management": (
            "Plant hybrids carrying Ht resistance genes or polygenic quantitative resistance, rotate out of continuous maize "
            "for 1–2 years, and manage surface infected corn stover."
        ),
        "recommended_approaches": (
            "Focus on protecting the ear leaf and leaves above the ear from pre-tasselling through R3 milk stage. "
            "Lower-leaf lesions before tasselling rarely justify treatment on resistant hybrids."
        ),
        "when_to_investigate": (
            "Scout 50+ plants across the field right before tasselling/silking, especially if moderate temperatures "
            "(18–27 °C) and prolonged wetness occur in continuous-maize fields."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Crop Rotation with Non-Host Crops (Soybean/Legumes/Small Grains)",
                    description="Break continuous maize-on-maize cycles for at least 1–2 seasons to allow stover-borne mycelium/conidia to decompose.",
                    cost_category="low",
                    expected_benefit="Substantially lowers early lower-leaf primary infection inside the field.",
                    limitations="Does not stop airborne conidia arriving from adjacent unrotated maize fields.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Maize Doctor; USDA / Purdue Extension Corn Pathology",
                ),
                _sol(
                    title="Residue Management & Balanced Fertility",
                    description="Incorporate or shred heavily infected corn stover where erosion permits and avoid potassium deficiency.",
                    cost_category="low",
                    expected_benefit="Accelerates residue decomposition and supports stalk/leaf integrity.",
                    limitations="Conservation tillage systems must balance residue burial against soil erosion risk.",
                    timing="preventive",
                    suitable_stages=["germination", "vegetative"],
                    reference_source="CABI CPC / Extension Corn IPM",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Biological Residue Decomposers & Trichoderma/Bacillus Sprays",
                    description="Encourage microbial stover breakdown and test locally registered Bacillus/Trichoderma bio-protectants in high-value organic sweet corn.",
                    cost_category="moderate",
                    expected_benefit="Reduces primary inoculum carryover and offers mild foliar protection.",
                    limitations="Field-scale foliar biocontrol efficacy in tall dent maize is limited compared to genetic resistance.",
                    timing="preventive",
                    suitable_stages=["vegetative", "tasselling"],
                    reference_source="ATTRA / Organic Maize Pest Management Guides",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Foliar Fungicides at VT/R1 (Susceptible Hybrids Reaching Threshold)",
                    description=(
                        "If scouting around tasselling (VT) to silking (R1) confirms lesions on the 3rd leaf below the ear leaf (or above) in ≥50% of susceptible plants under humid forecasts, "
                        "extension guides reference registered FRAC 11 (strobilurin), FRAC 3 (triazole), or FRAC 7 (SDHI) multi-mode mixtures per label rules. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Protects ear-leaf photosynthesis during peak kernel-filling period.",
                    limitations="Rarely economical on moderately resistant hybrids when lesions stay confined below the ear leaf or after R5 dent stage.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tasselling", "silking"],
                    reference_source="Crop Protection Network (CPN) — Northern Corn Leaf Blight",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Multi-Gene Resistant Maize Hybrids",
                    description="Select locally adapted hybrids rated high for NCLB polygenic resistance (with race-matched Ht genes).",
                    cost_category="moderate",
                    expected_benefit="Most cost-effective, season-long protection eliminating unnecessary fungicide applications.",
                    limitations="Pathogen races (e.g., Race 1, Race 23N) can overcome individual Ht genes if polygenic background is weak.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT / Crop Protection Network",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Common Rust (Puccinia sorghi)": {
        "disease": "Common Rust (Puccinia sorghi)",
        "crop": "maize",
        "pathogen": "Puccinia sorghi — Basidiomycete obligate rust fungus",
        "overview": (
            "A wind-borne rust producing cinnamon-brown powdery pustules on both upper and lower leaf surfaces of maize. "
            "Rarely causes major loss in resistant dent hybrids unless cool-wet weather hits very early on susceptible sweet corn."
        ),
        "favorable_conditions": (
            "Cool-to-moderate temperatures (16–23 °C), high humidity (≥95% or dew), and overcast conditions; "
            "note that hot dry weather (>28–30 °C) sharply slows rust development."
        ),
        "scouting_symptoms": [
            "Oval-to-elongated cinnamon-brown pustules rupturing through the epidermis on BOTH upper and lower leaf surfaces.",
            "Rust-colored spore dust rubbing onto fingers; pustules turning brownish-black late in the season.",
        ],
        "preventive_management": (
            "Select hybrids with strong Common Rust tolerance/Rp resistance genes and avoid late planting in cool highland/winter maize valleys."
        ),
        "recommended_approaches": (
            "Distinguish Common Rust (pustules on both leaf sides, favors 16–23 °C) from Southern Rust. "
            "Field corn hybrids rarely require fungicide intervention unless premature upper-leaf epidemic occurs under cool-moist weather."
        ),
        "when_to_investigate": (
            "Scout leaves when temperatures sit between 16–23 °C with heavy morning dew, especially in sweet corn or seed-production inbreds."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Optimal Planting Window & Weed/Alternate-Host Control",
                    description="Plant early within the recommended schedule so vegetative canopy passes before cool-humid late peaks (or vice versa in rabi/winter maize).",
                    cost_category="low",
                    expected_benefit="Reduces overlap between susceptible young leaves and peak airborne spore deposition.",
                    limitations="Cannot block spores blown long distances from subtropical overwintering zones.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Maize Doctor; CABI CPC",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Tolerant Open-Pollinated / Organic Hybrids & Sulfur Guard",
                    description="Prioritize rust-tolerant genetics; in specialty organic sweet corn verify locally allowed sulfur or bio-protectants prior to silking.",
                    cost_category="low",
                    expected_benefit="Genetic tolerance suppresses pustule density cleanly without chemical inputs.",
                    limitations="Contact protectants require repeat coverage on rapidly expanding leaves.",
                    timing="preventive",
                    suitable_stages=["germination", "vegetative"],
                    reference_source="OMRI / University Extension Sweet Corn Guides",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Rust Fungicides (Susceptible Sweet Corn / Seed Crops Only)",
                    description=(
                        "Commercial dent maize seldom warrants sprays for Common Rust. Only in confirmed susceptible sweet corn, popcorn, or inbred seed blocks reaching regional pustule thresholds prior to tasselling/silking, "
                        "extension sources cite registered FRAC 11, FRAC 3, or FRAC M03 protectants per product label. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Protects ear quality and prevents premature leaf firing in susceptible specialty lines.",
                    limitations="Unnecessary if weather warms above 28–30 °C (which naturally stalls P. sorghi) or on tolerant hybrids.",
                    timing="scouting_and_intervention",
                    suitable_stages=["vegetative", "tasselling", "silking"],
                    reference_source="Crop Protection Network; USDA Extension Maize Guides",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Rp-Gene & Polygenic Resistant Hybrids",
                    description="Use hybrids selected for quantitative adult-plant resistance to Puccinia sorghi.",
                    cost_category="moderate",
                    expected_benefit="Provides dependable protection across seasons without spraying.",
                    limitations="Single major Rp genes may eventually be matched by rare virulent rust races.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Maize Breeding & Pathology",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Downy Mildew (Peronosclerospora spp.)": {
        "disease": "Downy Mildew (Peronosclerospora spp.)",
        "crop": "maize",
        "pathogen": "Peronosclerospora spp. (e.g., P. sorghi, P. philippinensis) — Oomycete (water mold)",
        "overview": (
            "A systemic oomycete (not a true fungus) that infects young maize seedlings via soil-borne oospores or morning "
            "conidia. Infected plants become chlorotic, stunted, produce sterile/malformed 'crazy top' tassels, and yield zero grain."
        ),
        "favorable_conditions": (
            "Warm nights (20–26 °C), saturating nocturnal humidity (>90%) or surface dew/waterlogging during the first "
            "2–4 weeks after emergence, and presence of wild sorghum/Saccharum grassy hosts."
        ),
        "scouting_symptoms": [
            "Sharp pale-yellow chlorotic streaking starting cleanly at the base of newly emerging leaves ('half-leaf chlorosis').",
            "Fine white downy/powdery sporangial growth visible on the underside of chlorotic leaves early in the morning.",
            "Severe stunting, narrow upright leaves, and proliferated leafy tassels ('crazy top').",
        ],
        "preventive_management": (
            "CRITICAL: Systemic Downy Mildew cannot be cured once plants are infected! Control relies on resistant hybrids, "
            "certified fungicide-treated seed (oomycete-active), early roguing of symptomatic seedlings, and field drainage."
        ),
        "recommended_approaches": (
            "Note: Standard true-fungus fungicides (like triazoles) DO NOT control oomycetes. Scout seedlings at V1–V5 "
            "early morning and rogue infected plants immediately before secondary sporangia infect neighbors."
        ),
        "when_to_investigate": (
            "Inspect young seedlings (germination through V5 vegetative) early in the morning whenever warm humid nights "
            "and surface wetness occur."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Early Roguing of Chlorotic Seedlings & Grassy Weed Sanitation",
                    description="Pull and destroy systemically streaked young plants immediately upon spotting (bury/compost off-field) and clear wild sorghum/Johnsongrass hosts.",
                    cost_category="low",
                    expected_benefit="Stops nocturnal sporangia from spreading to nearby healthy young plants.",
                    limitations="Does not save the already-systemic seedling; must be done diligently in weeks 1–4.",
                    timing="scouting_and_intervention",
                    suitable_stages=["germination", "seedling", "vegetative"],
                    reference_source="CIMMYT Maize Doctor — Downy Mildew; ICAR-IIMR",
                ),
                _sol(
                    title="Surface Drainage & Avoid Low-Spot Waterlogging",
                    description="Level fields and provide drainage furrows so germinating seedlings do not stand in saturated soil.",
                    cost_category="low",
                    expected_benefit="Reduces zoospore/oomycete infection pressure at emergence.",
                    limitations="Extreme continuous monsoon rain may still sustain high night humidity.",
                    timing="preventive",
                    suitable_stages=["germination", "seedling"],
                    reference_source="FAO / CIMMYT Tropical Maize Management",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Clean Seed Selection, Rotation & Composted Bio-Agents",
                    description="Use strictly disease-free dry seed (seed drying <12% moisture kills internal mycelium), rotate with pulses/oilseeds, and apply Pseudomonas/Trichoderma soil amendments.",
                    cost_category="moderate",
                    expected_benefit="Seed drying and non-host rotation break seed-borne and oospore carryover.",
                    limitations="Bio-agents alone cannot stop severe nocturnal epidemic pressure on susceptible cultivars.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-IIMR Maize Pathology Advisories",
                ),
            ],
            "chemical": [
                _sol(
                    title="Oomycete-Specific Seed Treatment in Endemic Zones (Never Foliar Triazoles)",
                    description=(
                        "Because Peronosclerospora is an oomycete, ordinary triazole fungicides are ineffective. In endemic downy-mildew regions, official extension packages specify "
                        "certified commercial seed treated with registered phenylamides (e.g., metalaxyl-M / mefenoxam — FRAC 4) where resistance is absent, strictly per registered label. "
                        "Post-symptom foliar spraying is generally ineffective once systemic chlorosis appears. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Protects emerging seedlings during the vulnerable first 3–4 weeks in endemic fields.",
                    limitations="FRAC 4 resistance has been documented in some Asian maize regions; ineffective if applied after systemic infection.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT / CABI Compendium; FRAC Oomycete Guidelines",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Downy-Mildew-Resistant Maize Hybrids",
                    description="Deploy locally bred downy-mildew-resistant hybrids (e.g., CIMMYT/ICAR/SE-Asian resistant lines) in endemic belts.",
                    cost_category="moderate",
                    expected_benefit="Provides robust genetic defense throughout the susceptible juvenile phase.",
                    limitations="Regional resistance screening varies by Peronosclerospora species.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT Tropical Maize Breeding Program",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Gray Leaf Spot (Cercospora zeae-maydis)": {
        "disease": "Gray Leaf Spot (Cercospora zeae-maydis)",
        "crop": "maize",
        "pathogen": "Cercospora zeae-maydis — Ascomycete residue-borne fungus",
        "overview": (
            "A slow-incubating (14–21 day latent period) foliar disease forming sharp, rectangular tan-to-gray lesions "
            "strictly bounded by leaf veins. Thrives under warm-humid microclimates and continuous no-till corn."
        ),
        "favorable_conditions": (
            "Warm temperatures (22–30 °C), prolonged high relative humidity (≥90% for 12+ hours daily), overcast valleys/fog, "
            "and abundant corn stover on the soil surface."
        ),
        "scouting_symptoms": [
            "Narrow rectangular tan-brown lesions with remarkably straight parallel edges delimited strictly by secondary leaf veins ('matchstick' lesions).",
            "Older lesions turning dull silver-gray during humid mornings as fungal conidia sporulate.",
        ],
        "preventive_management": (
            "Choose hybrids with high GLS resistance ratings, rotate out of continuous maize (residue takes 1–2 years to degrade), "
            "and manage surface residue where tillage is appropriate."
        ),
        "recommended_approaches": (
            "Because GLS lesions take 2–3 weeks to appear after infection, evaluate weather trends alongside lower-leaf scouting "
            "from V10 through tasselling/silking (VT/R1)."
        ),
        "when_to_investigate": (
            "Inspect lower leaves (below the ear) ahead of tasselling whenever warm (22–30 °C), muggy, prolonged high-humidity weather occurs in continuous maize."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="1–2 Year Crop Rotation Away From Maize",
                    description="Rotate fields to soybean, legumes, or small grains until surface corn residue decomposes.",
                    cost_category="low",
                    expected_benefit="Markedly reduces primary spore load inside the field since C. zeae-maydis survives strictly on corn debris.",
                    limitations="Airborne spores can still blow short-to-medium distances from neighboring zero-till corn.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="Crop Protection Network (CPN) — Gray Leaf Spot",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Stover Shredding & Soil Microbial Decomposition + Resistant Open Hybrids",
                    description="Chop/spread harvest residue evenly to accelerate microbial breakdown and pair with high-GLS-rated hybrids.",
                    cost_category="low",
                    expected_benefit="Speeds decomposition of overwintering fungal stroma without full inversion tillage.",
                    limitations="Does not eliminate heavy stover inoculum within a single cool off-season.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="USDA / Extension Conservation Tillage & Corn IPM",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered VT/R1 Foliar Fungicides (Susceptible Hybrids + Humid Weather)",
                    description=(
                        "If scouting at VT–R1 confirms rectangular lesions approaching the 3rd leaf below the ear on susceptible hybrids under persistent ≥90% humidity, "
                        "extension programs reference registered FRAC 11 + FRAC 3/7 pre-mixes in strict adherence to label and resistance guidelines. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Preserves upper ear-zone leaves through grain filling.",
                    limitations="GLS resistance to single-mode FRAC 11 strobilurins is widespread; avoid solo QoIs and avoid unnecessary late sprays after R4.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tasselling", "silking"],
                    reference_source="Crop Protection Network; FRAC Maize Fungicide Guidelines",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="High-Tolerance Hybrid Selection & Field History Mapping",
                    description="Deploy top-rated GLS-tolerant maize hybrids specifically in humid bottomlands, foggy valleys, or continuous-corn blocks.",
                    cost_category="moderate",
                    expected_benefit="Consistently cuts yield loss by >50–80% in high-risk microclimates without chemical reliance.",
                    limitations="Even tolerant hybrids can show lower-leaf flecking in severe epidemic years.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CIMMYT / University Maize Hybrid Trial Bulletins",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },

    # =========================================================================
    # SUGARCANE (Saccharum officinarum) — 4 Diseases
    # =========================================================================
    "Red Rot (Colletotrichum falcatum)": {
        "disease": "Red Rot (Colletotrichum falcatum)",
        "crop": "sugarcane",
        "pathogen": "Colletotrichum falcatum (teleomorph Glomerella tucumanensis) — Ascomycete fungus",
        "overview": (
            "Often called the 'cancer of sugarcane', Red Rot destroys internal stalk parenchyma, inverting sucrose into "
            "alcohol/acids and causing drying of the spindle leaf, stalk hollowing, and catastrophic sugar recovery loss."
        ),
        "favorable_conditions": (
            "Warm temperatures (25–32 °C), high humidity, waterlogging/poor drainage during monsoon, stalk borer/mechanical "
            "wounds, and planting infected seed setts."
        ),
        "scouting_symptoms": [
            "Yellowing and drying of the 3rd or 4th top crown leaf from the margins downward, progressing to whole-clump wilting.",
            "Splitting the stalk lengthwise reveals bright red internal tissues interrupted by characteristic HORIZONTAL WHITE BANDS.",
            "Distinct sour/alcoholic odor from split infected stalks.",
        ],
        "preventive_management": (
            "CRITICAL: No foliar spray cures internal Red Rot! Plant strictly disease-free nursery setts from heat-treated "
            "(moist hot air / aerated steam) seed crops, avoid ratooning infected fields, drain waterlogged furrows, and never flood-irrigate from infected plots into clean plots."
        ),
        "recommended_approaches": (
            "Check seed-cane cut ends rigorously before planting (reject any sett showing pith reddening). In standing "
            "fields, split suspicious drying canes to check for white-banded red rot and rogue entire infected clumps."
        ),
        "when_to_investigate": (
            "Split canes exhibiting unexplained top-leaf yellowing/wilting whenever warm-wet or waterlogged conditions occur during tillering and grand growth."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Strict Sett Selection, Clump Roguing & Field Drainage",
                    description="Discard any seed sett with reddish pith at the cut ends; dig out, remove, and destroy entire wilting clumps from fields; open drainage trenches to prevent standing water.",
                    cost_category="low",
                    expected_benefit="Prevents primary sett-borne establishment and limits irrigation-water spread of spores.",
                    limitations="Does not salvage stalks whose internal pith is already colonized.",
                    timing="preventive",
                    suitable_stages=["germination", "tillering", "grand-growth"],
                    reference_source="ICAR-Sugarcane Breeding Institute (SBI) Red Rot Advisory",
                ),
                _sol(
                    title="Avoid Ratooning Infected Blocks & Practice Crop Rotation",
                    description="Do not keep a ratoon crop from fields showing Red Rot patches; rotate for 1–2 seasons with non-host crops (legumes/rice/green manure).",
                    cost_category="low",
                    expected_benefit="Breaks stubble-borne carryover inoculum in heavily affected plots.",
                    limitations="Forgoes ratoon cost savings in affected blocks.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-IISR / TNAU Sugarcane Crop Protection",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Trichoderma harzianum Bio-Enriched Farmyard Manure / Sett Treatment",
                    description="Apply Trichoderma-fortified compost in furrows at planting and ensure good stalk-borer biocontrol so borer tunnels do not let C. falcatum enter.",
                    cost_category="moderate",
                    expected_benefit="Suppresses free soil inoculum and seals wound-mediated entry pathways.",
                    limitations="Cannot eradicate deep vascular mycelium already inside planted setts.",
                    timing="preventive",
                    suitable_stages=["germination", "tillering"],
                    reference_source="ICAR-SBI Bio-Management Compendium for Sugarcane",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Pre-Plant Sett Dipping Only (No Effective Foliar Cure)",
                    description=(
                        "Foliar fungicide spraying is ineffective once Red Rot colonizes internal stalk tissues. Official sugarcane nursery protocols focus on pre-plant sett disinfection "
                        "using certified registered benzimidazole/triazole/strobilurin sett dips per official extension labels and worker PPE rules. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Disinfects superficial sett-surface spores at planting (especially when paired with heat therapy).",
                    limitations="Surface dips alone cannot penetrate deeply embedded internal mycelium inside severely infected seed canes.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-SBI / IISR Sugarcane Seed Nursery Protocol",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Aerated Steam / Moist Hot-Air Seed Therapy & Resistant Varieties",
                    description="Use mill/research-station Moist Hot Air Treatment (MHAT) or Aerated Steam Therapy (AST) foundation seed nurseries alongside Red-Rot-resistant varieties.",
                    cost_category="high",
                    expected_benefit="Delivers clean three-tier seed nurseries capable of virtually eliminating sett-borne primary infection.",
                    limitations="Requires specialized centralized heat-treatment chambers with tight temperature control to avoid bud kill.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-SBI Three-Tier Seed Programme; CABI CPC",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Sugarcane Smut (Sporisorium scitamineum)": {
        "disease": "Sugarcane Smut (Sporisorium scitamineum)",
        "crop": "sugarcane",
        "pathogen": "Sporisorium scitamineum (syn. Ustilago scitaminea) — Basidiomycete smut fungus",
        "overview": (
            "A systemic smut disease transforming the growing shoot apex into a characteristic long, black, whip-like "
            "sorus packed with billions of wind-borne teliospores. Severely stunts stalks and reduces ratoon productivity."
        ),
        "favorable_conditions": (
            "Hot temperatures (25–35 °C), dry-to-moderate humidity spells that disperse teliospores via wind alongside "
            "periodic moisture/dew for bud infection, and infected ratoon crops."
        ),
        "scouting_symptoms": [
            "Unmistakable long (up to 1 m), curved, pencil-thick black whip emerging from the central spindle shoot.",
            "Whip initially covered by a thin silvery membrane that ruptures to release clouds of dusty black spores.",
            "Excessive grassy tillering ('lanky', thin, weak canes) before or alongside whip emergence.",
        ],
        "preventive_management": (
            "Plant clean, hot-water-treated foundation setts of resistant cultivars; carefully cover emerging smut whips "
            "with a sack/bag BEFORE cutting and removing them so spores do not scatter across the field."
        ),
        "recommended_approaches": (
            "Never pull bare whips into the wind! Bag the whip first, cut below the infected node, uproot severely affected "
            "clumps, and replace heavily infected ratoon blocks."
        ),
        "when_to_investigate": (
            "Inspect young plant crops and ratoons every 10–14 days from tillering through grand growth, especially during hot (>28 °C) dry-windy spells."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Careful Bagged Whip Roguing",
                    description="Slip a moistened polythene/cloth bag gently over any emerging black whip BEFORE cutting, cut the shoot/clump cleanly, and burn/bury off-site.",
                    cost_category="low",
                    expected_benefit="Prevents billions of airborne teliospores from showering adjacent healthy buds and soil.",
                    limitations="Must be caught before the silvery sheath ruptures widely; systemic clumps often produce repeat whips.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "grand-growth"],
                    reference_source="BSES Australia / ICAR-SBI Sugarcane Smut Field Guide",
                ),
                _sol(
                    title="Limit Ratoon Cycles in Infected Blocks",
                    description="Avoid keeping multiple ratoons if whip incidence exceeds regional thresholds (~5–10% clumps); plow out and plant clean setts.",
                    cost_category="low",
                    expected_benefit="Ratoons amplify systemic smut exponentially; resetting breaks the epidemic.",
                    limitations="Requires replanting investment.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="CABI CPC / FAO Sugarcane IPM",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Hot-Water Sett Immersion & Clean Three-Tier Nurseries",
                    description="Immerse healthy seed setts in precisely temperature-controlled hot water per verified extension protocols (typically ~50–52 °C regimens) before planting.",
                    cost_category="moderate",
                    expected_benefit="Kills dormant mycelium inside buds without chemical fungicides.",
                    limitations="Strict thermometer calibration required; slightly prolonged or overheated immersion injures bud germination.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-SBI / BSES Heat Therapy Standards",
                ),
            ],
            "chemical": [
                _sol(
                    title="Pre-Plant Sett Fungicide Dip in Endemic Nurseries (No Foliar Spray)",
                    description=(
                        "Foliar sprays are ineffective against systemic sugarcane smut. Where nursery hygiene requires chemical sett protection, "
                        "official advisories cite registered triazole sett dips (e.g., triadimefon/propiconazole — FRAC 3) following local label and PPE mandates. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Improves bud protection on planted setts against soil-surface spore contamination.",
                    limitations="Cannot rescue standing smut-whip plants in the field.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-IISR / BSES Nursery Recommendations",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Smut-Resistant Sugarcane Cultivars",
                    description="Replace susceptible clones with regionally certified smut-resistant commercial varieties.",
                    cost_category="moderate",
                    expected_benefit="Only fully reliable, permanent defense in areas with widespread wind-borne smut spores.",
                    limitations="Transition requires phased nursery seed multiplication.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="BSES / ICAR-SBI Varietal Release Compendium",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Sugarcane Rust (Puccinia melanocephala)": {
        "disease": "Sugarcane Rust (Puccinia melanocephala)",
        "crop": "sugarcane",
        "pathogen": "Puccinia melanocephala (Brown Rust) — Basidiomycete obligate rust fungus",
        "overview": (
            "A foliar rust producing elongated reddish-brown pustules on sugarcane leaf undersides. Most damaging during "
            "active tillering and early grand-growth (crops 2–6 months old), slowing stalk elongation and biomass buildup."
        ),
        "favorable_conditions": (
            "Moderate temperatures (20–28 °C), nocturnal dew or prolonged high humidity (>85%), cooler morning breezes, "
            "and susceptible fast-growing young foliage; extreme heat (>33–35 °C) inhibits pustule expansion."
        ),
        "scouting_symptoms": [
            "Tiny elongated yellow flecks turning reddish-brown and erupting into narrow orange-brown pustules mainly on the LOWER leaf surface.",
            "Leaves prematurely browning, drying, and curling when pustules coalesce across young leaves.",
        ],
        "preventive_management": (
            "Cultivate rust-resistant varieties (primary defense), maintain balanced N-P-K nutrition, and avoid overly dense "
            "planting that retains overnight dew."
        ),
        "recommended_approaches": (
            "Observe young 2-to-5-month-old crops during mild-humid months. Older sugarcane stalks approaching maturation "
            "naturally show strong adult-plant tolerance."
        ),
        "when_to_investigate": (
            "Inspect leaf undersides of 1–5 month crops when mild-humid conditions (20–28 °C + morning wetness) persist."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Balanced N-K Fertilization & Drainage",
                    description="Avoid unbalanced heavy nitrogen spikes during cool-humid juvenile growth and prevent prolonged soil moisture stress.",
                    cost_category="low",
                    expected_benefit="Supports thicker cuticles and faster canopy progression past the susceptible juvenile window.",
                    limitations="Will not hold back severe rust on highly susceptible clones.",
                    timing="preventive",
                    suitable_stages=["tillering", "grand-growth"],
                    reference_source="USDA-ARS / Florida Sugarcane Extension Rust Guide",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Varietal Diversification Across Farm Blocks",
                    description="Never plant >30–40% of farm acreage to a single rust-susceptible clone; intersperse resistant varieties.",
                    cost_category="low",
                    expected_benefit="Limits farm-wide epidemic buildup if a rust race adapts.",
                    limitations="Preventive spatial planning measure.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="BSES / CABI Crop Protection Compendium",
                ),
            ],
            "chemical": [
                _sol(
                    title="Registered Rust Fungicides (High-Value Susceptible Plant Cane Only)",
                    description=(
                        "Fungicide treatment is rarely economical in resistant or older cane. Only when high-value susceptible plant cane (2–5 months old) experiences early defoliating pressure under mild-humid forecasts, "
                        "regional extension bulletins reference registered QoI/DMI/SDHI mixes (FRAC 11/3/7) per strict label rules. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="Preserves early stalk population and node elongation until temperatures rise or cane outgrows juvenile susceptibility.",
                    limitations="High-clearance spraying in tall sugarcane is impractical and uneconomical past 5–6 months.",
                    timing="scouting_and_intervention",
                    suitable_stages=["tillering", "grand-growth"],
                    reference_source="UF/IFAS Sugarcane Rust Management; FRAC Guidelines",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Resistant Cultivars (Bru1-Linked & Durable Clones)",
                    description="Select commercial sugarcane varieties with validated brown rust resistance (such as Bru1 or polygenic resistance).",
                    cost_category="moderate",
                    expected_benefit="Provides complete or near-complete field suppression without foliar inputs.",
                    limitations="Occasional new rust races require periodic varietal renewal.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="USDA-ARS Canal Point / ICAR-SBI Varietal Bulletins",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
    "Pokkah Boeng (Fusarium moniliforme)": {
        "disease": "Pokkah Boeng (Fusarium moniliforme)",
        "crop": "sugarcane",
        "pathogen": "Fusarium verticillioides / F. sacchari (syn. F. moniliforme / Gibberella fujikuroi complex) — Ascomycete fungus",
        "overview": (
            "An airborne Fusarium disease infecting the delicate central spindle whorl during rapid monsoon growth. "
            "Causes twisted/wrinkled chlorotic young leaves, ladder-like stalk lesions, and in severe 'top rot' cases, death of the growing point."
        ),
        "favorable_conditions": (
            "Warm temperatures (25–32 °C), sudden shift from hot dry pre-monsoon weather to high humidity and rain showers "
            "during rapid grand-growth elongation."
        ),
        "scouting_symptoms": [
            "Chlorotic (yellow-white) puckered or wrinkled bases on young emerging spindle leaves.",
            "Twisted, tangled, or torn young leaves ('knotted' tops) with reddish-brown longitudinal streaks.",
            "Knife-cut / ladder-like transverse necrotic lesions inside the upper stalk, sometimes progressing to foul-smelling Top Rot.",
        ],
        "preventive_management": (
            "Plant tolerant cultivars, maintain balanced micronutrients (avoid excess nitrogen prior to monsoon onset), "
            "and control top-shoot borers whose damage mimics and worsens Fusarium entry."
        ),
        "recommended_approaches": (
            "Distinguish mild chlorotic Pokkah Boeng (from which most stalks recover naturally once dry spells return) "
            "from severe Top Rot. Rogue irreversibly rotted tops and improve drainage."
        ),
        "when_to_investigate": (
            "Inspect young unfolding crown leaves every 7–10 days when early monsoon rains follow hot dry weather during grand growth."
        ),
        "solutions": {
            "low_cost": [
                _sol(
                    title="Rogue Top-Rot Stalks & Differentiate Mild Chlorosis",
                    description="Monitor mildly puckered crowns (many outgrow symptoms naturally) and cut/destroy stalks exhibiting terminal bud death (Top Rot) so spores do not spread.",
                    cost_category="low",
                    expected_benefit="Avoids unnecessary chemical sprays on recovering mild plants while limiting heavy spore buildup.",
                    limitations="Top-rotted stalks lose terminal elongation and induce undesirable side-shooting.",
                    timing="scouting_and_intervention",
                    suitable_stages=["grand-growth"],
                    reference_source="ICAR-IISR / SBI Pokkah Boeng Advisory",
                ),
                _sol(
                    title="Pre-Monsoon Nitrogen Restraint & Borer Control",
                    description="Complete nitrogen fertilization early before heavy rainy season so spindle tissue is not overly tender.",
                    cost_category="low",
                    expected_benefit="Reduces extreme rapid-elongation vulnerability during monsoon onset.",
                    limitations="Must be scheduled ahead of grand growth.",
                    timing="preventive",
                    suitable_stages=["tillering"],
                    reference_source="TNAU / UPCSR Sugarcane Management Guides",
                ),
            ],
            "organic_biological": [
                _sol(
                    title="Trichoderma viride / Bacillus subtilis Spindle-Zone Bio-Application",
                    description="Apply locally certified antagonistic bio-formulations to soil/stubble and early tillers where extension bulletins recommend them.",
                    cost_category="moderate",
                    expected_benefit="Reduces saprophytic Fusarium populations on lower sheaths and soil debris.",
                    limitations="Limited curative reach inside tightly rolled spindle whorls once top rot begins.",
                    timing="preventive",
                    suitable_stages=["tillering", "grand-growth"],
                    reference_source="ICAR-IISR Biocontrol Studies on Pokkah Boeng",
                ),
            ],
            "chemical": [
                _sol(
                    title="Targeted Spindle Protection (Severe Knife-Cut / Seed Nurseries Only)",
                    description=(
                        "Mild chlorotic phases often recover without fungicides. Only in high-value nurseries or confirmed spreading knife-cut epidemics during prolonged wet monsoon spells, "
                        "regional sugarcane institutes mention registered carbendazim/copper-based or triazole protectants (FRAC 1/M01/3) per official label and registration rules. "
                        f"{CHEMICAL_LABEL_DISCLAIMER}"
                    ),
                    cost_category="moderate",
                    expected_benefit="May curb progression from foliar twisting to irreversible Top Rot when caught early.",
                    limitations="Dense grand-growth canopy makes spraying difficult; cannot revive dead apical buds.",
                    timing="scouting_and_intervention",
                    suitable_stages=["grand-growth"],
                    reference_source="ICAR-SBI / IISR Sugarcane Disease Advisories",
                ),
            ],
            "advanced_professional": [
                _sol(
                    title="Pokkah-Boeng-Tolerant Cultivars & Tissue-Culture Clean Seed",
                    description="Choose cultivars rated tolerant in local All-India / regional trials and establish nurseries with tissue-culture-derived clean foundation seed.",
                    cost_category="moderate",
                    expected_benefit="Significantly minimizes top-rot incidence in monsoon-prone sugarcane belts.",
                    limitations="Tolerance varies regionally with Fusarium species complexes.",
                    timing="preventive",
                    suitable_stages=["germination"],
                    reference_source="ICAR-SBI / CABI Crop Protection Compendium",
                ),
            ],
        },
        "uncertainty_disclosure": UNCERTAINTY_DISCLOSURE,
    },
}


def get_disease_management(disease_name: str) -> dict[str, Any] | None:
    """Return management profile for an exact disease name, or match case-insensitively."""
    if disease_name in DISEASE_MANAGEMENT_DB:
        return DISEASE_MANAGEMENT_DB[disease_name]
    target = disease_name.strip().lower()
    for key, val in DISEASE_MANAGEMENT_DB.items():
        if key.lower() == target or target in key.lower():
            return val
    return None


def list_crop_disease_management(crop_id: str) -> list[dict[str, Any]]:
    """Return all disease management profiles belonging to a specific crop."""
    clean = crop_id.strip().lower()
    return [v for v in DISEASE_MANAGEMENT_DB.values() if v["crop"] == clean]
