DRUG_KNOWN_DISEASES_QUERY = """
query ($chemblId: String!, $cursor: String, $size: Int) {
  drug(chemblId: $chemblId) {
    knownDrugs(cursor: $cursor, size: $size) {
      cursor
      rows {
        phase
        status
        disease { id name }
        target { id approvedSymbol approvedName }
      }
    }
  }
}
"""

# OpenTargets API v26.03+: Drug.knownDrugs moved to Drug.indications
DRUG_INDICATIONS_QUERY_V26 = """
query ($chemblId: String!) {
  drug(chemblId: $chemblId) {
    indications {
      count
      rows {
        id
        maxClinicalStage
        disease { id name }
        clinicalReports {
          trialOverallStatus
          trialPhase
          clinicalStage
        }
      }
    }
  }
}
"""

DRUG_MOA_QUERY = """
query ($chemblId: String!) {
  drug(chemblId: $chemblId) {
    mechanismsOfAction {
      rows {
        mechanismOfAction
        targetName
        targets { id approvedSymbol approvedName }
        references { source }
      }
    }
  }
}
"""

# OpenTargets API v26.03+: Target.knownDrugs moved to Target.drugAndClinicalCandidates
TARGET_DRUGS_QUERY_V26 = """
query ($id: String!) {
  target(ensemblId: $id) {
    drugAndClinicalCandidates {
      count
      rows {
        id
        maxClinicalStage
        drug {
          id
          name
          mechanismsOfAction {
            rows {
              actionType
              mechanismOfAction
              targets { id }
            }
          }
        }
        diseases {
          diseaseFromSource
          disease { id name }
        }
        clinicalReports {
          trialOverallStatus
          trialPhase
          clinicalStage
        }
      }
    }
  }
}
"""

TARGET_DRUGS_QUERY = """
query ($id: String!, $cursor: String, $size: Int) {
  target(ensemblId: $id) {
    knownDrugs(cursor: $cursor, size: $size) {
      cursor
      rows {
        phase
        status
        disease { id name }
        drug { id name mechanismsOfAction { rows { mechanismOfAction targets { id }}}}
      }
    }
  }
}
"""


TARGET_ASSOC_QUERY = """
query ($id: String!) {
  target(ensemblId: $id) {
    associatedDiseases(page: {size: 2500, index: 0}) {
      rows { score disease { id name } }
    }
  }
}
"""

TARGET_ASSOC_PAGED_QUERY = """
query ($id: String!, $index: Int!, $size: Int!) {
  target(ensemblId: $id) {
    associatedDiseases(page: {size: $size, index: $index}) {
      count
      rows { score disease { id name } }
    }
  }
}
"""



TARGET_PATHWAYS_QUERY = """
query ($id: String!) {
  target(ensemblId: $id) {
    id
    approvedSymbol
    pathways { pathwayId pathway topLevelTerm }
  }
}
"""


DISEASE_KNOWN_DRUGS_QUERY = """
query ($efoId: String!, $freeTextQuery: String, $cursor: String, $size: Int) {
  disease(efoId: $efoId) {
    id
    name
    knownDrugs(
      cursor: $cursor,
      freeTextQuery: $freeTextQuery,
      size: $size
    ) {
      cursor
      rows {
        phase
        status
        drugType
        mechanismOfAction
        disease {
          id
          name
        }
        drug {
          id
          name
        }
        target {
          id
          approvedSymbol
          approvedName
        }
      }
    }
  }
}
"""

# OpenTargets API v26.03+: Disease.knownDrugs moved to Disease.drugAndClinicalCandidates
DISEASE_DRUG_AND_CLINICAL_CANDIDATES_QUERY_V26 = """
query ($efoId: String!) {
  disease(efoId: $efoId) {
    id
    name
    drugAndClinicalCandidates {
      count
      rows {
        id
        maxClinicalStage
        drug {
          id
          name
          drugType
          mechanismsOfAction {
            rows {
              mechanismOfAction
            }
          }
        }
        clinicalReports {
          trialOverallStatus
          trialPhase
          clinicalStage
        }
      }
    }
  }
}
"""


# DISEASE_TARGET_ASSOC_QUERY = """
# query ($id: String!) {
#   disease(efoId: $id) {
#     id
#     name
#     associatedTargets(page: {size: 2500, index: 0}) {
#       rows {
#         score
#         target { id approvedSymbol approvedName }
#       }
#     }
#   }
# }

# """



DISEASE_TARGET_ASSOC_QUERY = """
query ($id: String!) {
  disease(efoId: $id) {
    id
    name
    associatedTargets(page: {size: 2500, index: 0}) {
      rows {
        score
        target { id approvedSymbol approvedName }
      }
    }
  }
}
"""

DISEASE_TARGETS_PAGED_QUERY = """
query DiseaseTargets($id: String!, $index: Int!, $size: Int!) {
  disease(efoId: $id) {
    associatedTargets(page: { index: $index, size: $size }) {
      count
      rows {
        score
        target { id approvedSymbol approvedName }
      }
    }
  }
}
"""
