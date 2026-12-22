package org.palladiosimulator.blockchainsystems.threesim.simulation.results;

/**
 * Per-replication diagnostics (AC_fix_plan item 4), built once by ThreesimSimulationMonitor when
 * the round terminates and carried on ThreesimSimulationRoundResult. Serialized as one object per
 * round in the top-level "replicationDiagnostics" array; deliberately not an OutputMetric, so it is
 * never averaged into averageSimulationRoundResult (the depth fields are null where undefined).
 *
 * Duplicate counters (decision Q4): "ChainOrPool" = dropped by the pre-existing chain/orphan-pool
 * checks of BlockPropagationStrategy; "KnownSetOnly" = dropped only by the new known-block set.
 * "Network" sums over all nodes, "Attacker" over attacker nodes only.
 *
 * @param attackerBlocksMined            blocks mined by attacker nodes (published or not, incl. abandoned)
 * @param totalBlocksMined               blocks mined by all nodes, incl. stale ones
 * @param unpublishedAttackerBlocksAtEnd unpublished attacker blocks at termination, any branch
 * @param attackerHoldsRoundOpenAtEnd    the Q2/Q3 end-rule test at termination (only true for an unresolved round)
 * @param honestAdoptionDepthMax         max over honest nodes of the depth of the earliest reorg that put S on
 *                                       their chain; null unless status is success or if no such node
 * @param honestAdoptionDepthMedian      median of the same (mean of the two middle values for an even count)
 * @param honestNodesWithAdoptionReorg   number of honest nodes with such a reorg; null unless success
 * @param honestNodeCount                number of honest nodes
 * @param honestOutcomeDisagreementAtEnd honest nodes whose outcome (canonical chain contains a block of X, the
 *                                       attacker blocks that appeared in any recorded replacing chain) differs
 *                                       from the status witness's outcome at termination; 0 in every resolved round
 * @param droppedUnpublishableAttackerBlocks hidden attacker blocks dropped because they could no longer be
 *                                       published (trail-stubborn defensive drop, AD 5.5); non-zero is a finding
 * @param simulatedDurationMs            simulated time from the start of the round (time 0) to the moment its end
 *                                       was decided: the occurrence time of the last processed event. Blocks are
 *                                       counted up to that same moment, so blocks / duration is a rate over one
 *                                       window (the clock's value at loop exit is the next, unprocessed slice)
 * @param miningSchedulesWhilePendingAttacker  attacker nodes: mining events scheduled while one was still pending
 *                                       and not cancelled by the caller first (MiningProcessImpl). Since the
 *                                       AH fix each is a harmless resample; before it, each left a second
 *                                       pending event (the old double-scheduling bug)
 * @param miningSchedulesWhilePendingNetwork   the same, summed over all nodes
 *
 * AK_v2 fields (null unless status is success where stated; all null/0 for attack types without an attempt record):
 * @param displacedHonestMax             A.2(1): max over honest nodes of the blocks of the node's preferred chain just
 *                                       before it adopted the measured attempt's lineage that lie above that adoption
 *                                       reorganization's common ancestor (where the node's branch splits from the final
 *                                       attacker branch, not the fork point F; AN_check13) and are not on its final
 *                                       chain; nodes that adopted without a reorganization count 0 (success only)
 * @param displacedHonestMedian          the median of the same (mean of the two middle values for an even count)
 * @param honestNodesAdoptedWithoutReorg honest nodes holding the lineage without any recorded reorganization (success)
 * @param displacedNetwork               A.2(2): size of the union of the per-node displaced block sets of
 *                                       displacedHonestMax, so >= displacedHonestMax by construction (success)
 * @param displacedNetworkBeforeResolution the same, restricted to blocks mined at or before the first resolution time
 * @param attackForkPointHeight          height of the measured attempt's fork point F (success)
 * @param decisiveDepthHonest            D: new tip - common ancestor of the earliest honest-node reorganization whose
 *                                       replacing chain contains S (decision E-2); null unless success
 * @param measuredAttemptState           OPEN / ABANDONED / ADOPTED of the measured attempt at the end, null if none
 * @param drainCount                     freeze-and-drain phases of the round (B.1)
 * @param drainDurationMs                simulated time spent draining (sum over the round's drains)
 * @param attackerSwitchedToHonestAtMs   time the attacker started mining honestly (option (ii)), null if never
 * @param miningPendingInvariantViolationsNetwork  times a mining node was left without exactly one pending mining
 *                                       event (item C), summed over all nodes
 * @param miningPendingInvariantViolationsAttacker the same, attacker nodes only
 * @param droppedWithheldAtSwitch        option (ii): withheld attacker blocks dropped (never published, distributed
 *                                       or appended) when the attacker switched to honest mining; they can only
 *                                       belong to an attempt after the measured one
 * @param measuredAttemptWithheldAtResolution withheld blocks of the measured attempt at the moments the outcome
 *                                       became resolved, counted from the mined-block registry (blocks of the open
 *                                       measured attempt no node has appended); must always be 0
 * @param crashEnabled					 Signalizes if the system has a crash event
 * @param crashTime						 is -1 when no crash happened
 * @param crashBeforeAttackResolution	 true, when crash happened during the attack episode
 * 										 false, when no crash happened during the episode
 */
public record ReplicationDiagnostics(
        long attackerBlocksMined,
        long totalBlocksMined,
        int unpublishedAttackerBlocksAtEnd,
        boolean attackerHoldsRoundOpenAtEnd,
        long duplicateBodiesDroppedChainOrPoolNetwork,
        long duplicateBodiesDroppedKnownSetOnlyNetwork,
        long duplicateInvsIgnoredChainOrPoolNetwork,
        long duplicateInvsIgnoredKnownSetOnlyNetwork,
        long duplicateBodiesDroppedChainOrPoolAttacker,
        long duplicateBodiesDroppedKnownSetOnlyAttacker,
        long duplicateInvsIgnoredChainOrPoolAttacker,
        long duplicateInvsIgnoredKnownSetOnlyAttacker,
        Long honestAdoptionDepthMax,
        Double honestAdoptionDepthMedian,
        Integer honestNodesWithAdoptionReorg,
        int honestNodeCount,
        int honestOutcomeDisagreementAtEnd,
        long droppedUnpublishableAttackerBlocks,
        long simulatedDurationMs,
        long miningSchedulesWhilePendingAttacker,
        long miningSchedulesWhilePendingNetwork,
        Long displacedHonestMax,
        Double displacedHonestMedian,
        Integer honestNodesAdoptedWithoutReorg,
        Long displacedNetwork,
        Long displacedNetworkBeforeResolution,
        Long attackForkPointHeight,
        Long decisiveDepthHonest,
        String measuredAttemptState,
        int drainCount,
        long drainDurationMs,
        Long attackerSwitchedToHonestAtMs,
        long miningPendingInvariantViolationsNetwork,
        long miningPendingInvariantViolationsAttacker,
        long droppedWithheldAtSwitch,
        long measuredAttemptWithheldAtResolution,
        boolean crashEnabled,
        long crashTime,
        boolean crashBeforeAttackResolution) {
}
