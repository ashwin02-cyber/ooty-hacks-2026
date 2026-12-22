// Demonstration fixtures for Feature 2: Regional Impact Assessment & Emergency Action Recommendations
// All fields follow the agreed snake_case contract.
// Clearly labelled as DEMONSTRATION DATA (non-live) with synthetic Mudumalai-region placeholders.
// Actual verified impacts and predicted future exposures are strictly separated.
// Unavailable exposure dimensions are explicitly null (never fabricated).

export const IMPACT_DEMO_PROVENANCE = {
  is_demonstration: true,
  label: 'DEMONSTRATION DATA',
  note: 'Simulated Mudumalai-Region regional impact and explainable recommendation fixtures (illustrative, non-live).',
}

export const DEMO_IMPACT_ASSESSMENT = {
  incident_id: 'INC-MUD-DEMO-01',
  assessment_complete: false,
  incomplete_reasons: [
    'Live census / population density layer not yet connected; human_exposure marked incomplete where unverified.',
    'Organiser GIS infrastructure overlay pending confirmation.',
  ],
  actual_affected_regions: [
    {
      region_id: 'REG-ACT-01',
      region_name: 'North Mudumalai Forest Block (Illustrative)',
      bounds: { min_row: 22, max_row: 28, min_col: 27, max_col: 35 },
      residential_exposure: 'none_observed',
      environmental_exposure: 'HIGH',
      infrastructure_exposure: 'LOW',
      human_exposure: null,
      verified_at: '2026-12-21T09:40:00+05:30',
    },
  ],
  threatened_regions: [
    {
      region_id: 'REG-THR-01',
      region_name: 'East Mudumalai Timber Corridor (Illustrative)',
      bounds: { min_row: 20, max_row: 31, min_col: 35, max_col: 43 },
      residential_exposure: 'LOW',
      environmental_exposure: 'CRITICAL',
      infrastructure_exposure: 'MODERATE',
      human_exposure: 'MODERATE',
      verified_at: '2026-12-21T09:40:00+05:30',
    },
  ],
  predicted_exposure_regions: [
    {
      region_id: 'REG-PRD-01',
      region_name: 'Northeast Mudumalai Approach Slope (T+3 to T+6, Illustrative)',
      bounds: { min_row: 14, max_row: 22, min_col: 38, max_col: 48 },
      residential_exposure: 'MODERATE',
      environmental_exposure: 'HIGH',
      infrastructure_exposure: 'HIGH',
      human_exposure: null,
      prediction_step: 'T+06 (60 min)',
    },
  ],
}

export const DEMO_RECOMMENDATIONS = [
  {
    recommendation_id: 'REC-2026-01',
    incident_id: 'INC-MUD-DEMO-01',
    priority: 'CRITICAL',
    action_title: 'Reinforce Column 43 Firebreak & Withdraw FF-014',
    status: 'pending',
    reason: 'Predicted NE spread crosses R24:C35 within 20 minutes under 31 km/h ENE wind.',
    supporting_evidence: [
      'AI spread probability >= 0.78 along cells R22:C36 to R26:C40.',
      'Firefighter FF-014 currently 120 m from active perimeter.',
      'Multi-station dispatch shows 6-person shortage in Sector Alpha.',
    ],
    expected_benefit: 'Prevents entrapment of Crew FF-014 and protects East Mudumalai Timber Corridor.',
    potential_consequences: 'Temporary pause in direct flank attack on North Ridge for ~15 minutes.',
    incomplete_assessment_notes: 'Human exposure count unavailable without organiser census layer.',
    timestamp: '2026-12-21T09:41:00+05:30',
  },
  {
    recommendation_id: 'REC-2026-02',
    incident_id: 'INC-MUD-DEMO-01',
    priority: 'HIGH',
    action_title: 'Escalate 6 Reserve Personnel from Mudumalai East Demo Outpost',
    status: 'approved',
    reason: 'Current multi-station assignment (22/28) leaves a 6-personnel shortage on active flanks.',
    supporting_evidence: [
      'Mudumalai East Demo Outpost (Illustrative) has 4 personnel committed and 4 additional in reserve.',
      'South Demo Base Unit FF-019 is currently refilling (15% resource remaining).',
    ],
    expected_benefit: 'Closes personnel gap on Sector Bravo and enables continuous fireline patrol.',
    potential_consequences: 'Reduces East Outpost local standby coverage for 90 minutes.',
    incomplete_assessment_notes: null,
    timestamp: '2026-12-21T09:32:00+05:30',
  },
  {
    recommendation_id: 'REC-2026-03',
    incident_id: 'INC-MUD-DEMO-01',
    priority: 'MODERATE',
    action_title: 'Issue Pre-Advisory for Northeast Approach Corridor (Illustrative)',
    status: 'pending',
    reason: 'Predicted T+06 exposure envelope overlaps illustrative power-line and access road corridor.',
    supporting_evidence: [
      'Predicted spread envelope reaches Row 16–22, Col 38–48 if wind persists.',
      'Infrastructure exposure classified HIGH for predicted T+06 horizon.',
    ],
    expected_benefit: 'Provides 40+ minutes lead time for utility isolation and road access control.',
    potential_consequences: 'Non-urgent precautionary alert if containment holds at Column 43.',
    incomplete_assessment_notes: 'Exact feeder-line asset IDs pending infrastructure GIS layer.',
    timestamp: '2026-12-21T09:28:00+05:30',
  },
  {
    recommendation_id: 'REC-2026-04',
    incident_id: 'INC-MUD-DEMO-01',
    priority: 'LOW',
    action_title: 'Maintain Baseline Acoustic & Smoke Patrol on South Corridor',
    status: 'executed',
    reason: 'South Corridor remains >800 m from active front with LOW terrain risk.',
    supporting_evidence: [
      'No active fire cells south of Row 38.',
      'Relative humidity steady at 26% in southern valley.',
    ],
    expected_benefit: 'Early detection of any unexpected spot ignitions.',
    potential_consequences: 'Minimal operational cost (2 patrol personnel).',
    incomplete_assessment_notes: null,
    timestamp: '2026-12-21T09:10:00+05:30',
  },
]
