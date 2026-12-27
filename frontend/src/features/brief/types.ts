import type { Match } from '../../api/client'
import type { Insight } from '../insights/types'
export const briefSections = [
  ['summary','Executive summary'], ['statistics','Match statistics'], ['attacking','Attacking analysis'],
  ['passing','Passing and progression'], ['defensive','Defensive analysis'], ['players','Player contributions'],
  ['findings','Tactical findings'], ['ai','AI explanations'], ['methodology','Methodology and limitations'],
] as const
export type SectionId = typeof briefSections[number][0]
export interface BriefTable { headers: string[]; rows: string[][] }
export interface BriefSection { id: SectionId; title: string; paragraphs: string[]; tables: BriefTable[]; insights: Insight[] }
export interface Brief { match: Match; source: Record<string, string | null> | null; report_version: string; sections: BriefSection[] }
export interface BriefFinding { id: string; title: string; lines: string[] }
export interface ViewSection { id: SectionId; title: string; paragraphs: string[]; tables: BriefTable[]; findings: BriefFinding[] }
export interface BriefView { title: string; score: string; context: string; provenance: string; sections: ViewSection[] }
