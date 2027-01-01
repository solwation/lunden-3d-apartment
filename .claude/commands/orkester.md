---
description: Kör den gemensamma, modelloberoende orkestern med Lundens projektregler
argument-hint: "[område eller issuenummer; utan argument båda Lunden-repona]"
---

Starta orkestern för området: $ARGUMENTS.

Läs och följ `AGENTS.md`, `CLAUDE.md` och [.orchestra/project.md](../../.orchestra/project.md).
Följ läsanvisningarna i [kärnan](../../.orchestra/shared/ORCHESTRA.md) för en kökörning.
Läs [kösamordningen](../../.orchestra/shared/COORDINATION.md) till startmarkören och
följ [Issueflow](../../.orchestra/shared/ISSUE-WORKFLOW.md).
Använd [arbetsagentens korta uppdrag](../../.orchestra/shared/WORKER.md) vid delegering.
Starta eller återuppta körningen på den här datorn även när andra datorer kör samma
köer. Välj nästa startbara lediga ärende enligt köordningen och den här datorns
kapacitet. Ta ett ärende först när dess agent börjar arbeta. Kontrollera övriga
öppna ärenden var för sig enligt [projektets ägarregel](../../.orchestra/project.md#claim-only-work-starting-now).
För färdiga överlämningar, följ [projektets integrationskö](../../.orchestra/project.md#integration-handoffs).

När varken originalet eller det publika projektet har något startbart ärende får
orkestern alltid hjälpa till med ärenden i Realism Foundry 3D utan att fråga igen.
Följ [projektets regel för Foundry](../../.orchestra/project.md#helping-foundry).

Svara på svenska. Projektpolicyn anger båda köerna, behörigheter, ansvar och tidsgränser.
Ändringsönskemål i chatten följer även [chattintaget](../../.orchestra/shared/ORCHESTRA.md#turn-chat-requests-into-work):
skapa/återanvänd ärenden. När agenten skapar/lägger till ett arbetsärende och ingen
orkester är aktiv startas samma kösession som detta kommando, även efter avslutad
tomgångsvakt. Vid sådant chattintag återanvänds en aktiv dirigent. Uttryckligt scope,
enbart ett avgränsat uppdrag/pass, uppskov eller stopp går före. ”Skapa issue” ensam betyder
inte ”registrera bara, börja inte arbeta”. Följ projektpolicyns körläge och timers.
Arbeta autonomt. Pusha granskat och testat arbete till `main` utan att fråga, även från molnsessioner,
och avsluta aldrig med en fråga om att pusha eller fortsätta
([regeln](../../.orchestra/project.md#decide-and-keep-moving)).
Regeln om chattintag hanteras inom en aktiv agentsession och installerar ingen extern daemon.
