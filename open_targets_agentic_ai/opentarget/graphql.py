# opentarget/graphql.py

# =========================================================
# Disease queries
# =========================================================

DISEASE_DRUGS_QUERY = """
query DiseaseDrugs($efoId: String!) {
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
              actionType
              targets { id approvedSymbol approvedName }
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


# =========================================================
# Drug queries
# =========================================================

DRUG_INDICATIONS_QUERY = """
query DrugIndications($chemblId: String!) {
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
query DrugMOA($chemblId: String!) {
  drug(chemblId: $chemblId) {
    mechanismsOfAction {
      rows {
        mechanismOfAction
        actionType
        targetName
        targets { id approvedSymbol approvedName }
        references { source }
      }
    }
  }
}
"""

DRUG_PROFILE_QUERY = """
query DrugProfile($chemblId: String!) {
  drug(chemblId: $chemblId) {
    id
    name
    description
    drugType
    maximumClinicalStage
    synonyms
    tradeNames
    crossReferences { source ids }
    childMolecules { id name }
    parentMolecule { id name }
    adverseEvents { count criticalValue }
  }
}
"""

DRUG_FULL_QUERY = """
query DrugFull($chemblId: String!) {
  drug(chemblId: $chemblId) {
    id
    name
    drugWarnings {
      warningType
      description
      toxicityClass
      efoIdForWarningClass
      efoTerm
      country
      year
      references { source id url }
    }
    pharmacogenomics {
      genotypeId
      genotype
      phenotypeText
      pgxCategory
      evidenceLevel
      variantRsId
      variantId
      literature
      isDirectTarget
      target { approvedSymbol }
      variantFunctionalConsequence { label }
    }
    adverseEvents {
      count
      criticalValue
      rows {
        name
        count
        logLR
        meddraCode
      }
    }
  }
}
"""

# =========================================================
# Target queries
# =========================================================

TARGET_DRUGS_QUERY = """
query TargetDrugs($id: String!) {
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

TARGET_ASSOC_PAGED_QUERY = """
query TargetDiseases($id: String!, $index: Int!, $size: Int!) {
  target(ensemblId: $id) {
    associatedDiseases(page: {size: $size, index: $index}) {
      count
      rows { score disease { id name } }
    }
  }
}
"""

TARGET_PATHWAYS_QUERY = """
query TargetPathways($id: String!) {
  target(ensemblId: $id) {
    id
    approvedSymbol
    pathways { pathwayId pathway topLevelTerm }
  }
}
"""

TARGET_FULL_QUERY = """
query CompleteTargetQuery($ensemblId: String!) {
  target(ensemblId: $ensemblId) {
    id
    approvedSymbol
    approvedName
    biotype
    functionDescriptions

    safetyLiabilities {
      event
      eventId
      datasource
      literature
      url
      effects { direction dosing }
      biosamples { tissueId tissueLabel cellLabel cellId cellFormat }
      studies { name type description }
    }

    pharmacogenomics {
      datasourceId
      datatypeId
      evidenceLevel
      genotype
      genotypeId
      studyId
      variantId
      variantRsId
      phenotypeText
      pgxCategory
      isDirectTarget
      drugs { drugFromSource drugId }
    }

    credibleSets(page: {size: 500, index: 0}) {
      count
      rows {
        studyId
        studyLocusId
        variant { id }
        pValueMantissa
        pValueExponent
        credibleSetlog10BF
        beta
        standardError
        confidence
      }
    }

    depMapEssentiality {
      tissueId
      tissueName
      screens {
        depmapId
        cellLineName
        diseaseCellLineId
        diseaseFromSource
        geneEffect
        expression
        mutation
      }
    }

    geneOntology {
      term { id label }
      aspect
      evidence
      geneProduct
      source
    }

    geneticConstraint {
      constraintType
      exp
      obs
      score
      oe
      oeLower
      oeUpper
      upperRank
      upperBin
      upperBin6
    }

    hallmarks {
      attributes { name description pmid }
      cancerHallmarks { label description pmid impact }
    }

    mousePhenotypes {
      modelPhenotypeId
      modelPhenotypeLabel
      targetInModel
      targetInModelEnsemblId
      targetInModelMgiId
      modelPhenotypeClasses { id label }
      biologicalModels { id allelicComposition geneticBackground literature }
    }

    homologues {
      speciesId
      speciesName
      homologyType
      targetGeneId
      targetGeneSymbol
      queryPercentageIdentity
      targetPercentageIdentity
      isHighConfidence
    }

    expressions {
      tissue { id label anatomicalSystems organs }
      rna { value zscore unit level }
      protein { level reliability cellType { name level reliability } }
    }

    tractability { modality label value }

    subcellularLocations { source termSL location }

    pathways { pathwayId pathway topLevelTerm }
  }
}
"""
