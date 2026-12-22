package org.palladiosimulator.blockchainsystems.core.crashes.events;

import java.util.Set;

public class CrashPlan {
	
	private final Set<String> crashingNodeIds;
    private final long crashDelay;
    private final long crashDuration;

    public CrashPlan(Set<String> crashingNodeIds, long crashDelay, long crashDuration) {
        this.crashingNodeIds = Set.copyOf(crashingNodeIds);
        this.crashDelay = crashDelay;
        this.crashDuration = crashDuration;
    }

    public Set<String> getCrashingNodeIds() {
        return crashingNodeIds;
    }

    public long getCrashDelay() {
        return crashDelay;
    }

    public long getCrashDuration() {
        return crashDuration;
    }

}
