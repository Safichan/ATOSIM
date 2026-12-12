package org.palladiosimulator.blockchainsystems.core.system;

import org.palladiosimulator.blockchainsystems.core.block.abstractions.Block;
import org.palladiosimulator.blockchainsystems.core.block.abstractions.BlockFactory;
import org.palladiosimulator.blockchainsystems.core.block.abstractions.BlockValidator;
import org.palladiosimulator.blockchainsystems.core.common.BlockchainSimulationObject;
import org.palladiosimulator.blockchainsystems.core.common.abstractions.Event;
import org.palladiosimulator.blockchainsystems.core.common.abstractions.Taggable;
import org.palladiosimulator.blockchainsystems.core.crashes.events.CrashEvent;
import org.palladiosimulator.blockchainsystems.core.crashes.events.RecoveryEvent;
import org.palladiosimulator.blockchainsystems.core.crashes.events.RecoveryTimeoutEvent;
import org.palladiosimulator.blockchainsystems.core.crashes.events.RecoveryTimeoutType;
import org.palladiosimulator.blockchainsystems.core.crashes.nodemodes.CrashMode;
import org.palladiosimulator.blockchainsystems.core.crashes.nodemodes.NodeMode;
import org.palladiosimulator.blockchainsystems.core.crashes.nodemodes.NormalMode;
import org.palladiosimulator.blockchainsystems.core.crashes.nodemodes.RecoveryMode;
import org.palladiosimulator.blockchainsystems.core.crashes.recovery.BlocksFirstRecovery;
import org.palladiosimulator.blockchainsystems.core.crashes.recovery.MessageDispatcher;
import org.palladiosimulator.blockchainsystems.core.crashes.recovery.RecoveryStrategy;
import org.palladiosimulator.blockchainsystems.core.crashes.recovery.RecoveryTimeoutRequest;
import org.palladiosimulator.blockchainsystems.core.geography.GeographicalRegion;
import org.palladiosimulator.blockchainsystems.core.propagation.PropagationStrategy;
import org.palladiosimulator.blockchainsystems.core.system.abstractions.Blockchain;
import org.palladiosimulator.blockchainsystems.core.system.abstractions.BlockchainSystemNodeBehavior;
import org.palladiosimulator.blockchainsystems.core.system.abstractions.BlockchainSystemNodeContext;
import org.palladiosimulator.blockchainsystems.core.system.abstractions.MiningProcess;
import org.palladiosimulator.blockchainsystems.core.system.abstractions.NodeP2PNetworkInterface;
import org.palladiosimulator.blockchainsystems.core.system.abstractions.OrphanBlockPool;
import org.palladiosimulator.blockchainsystems.core.transaction.abstractions.Transaction;
import org.palladiosimulator.blockchainsystems.core.transaction.abstractions.TransactionSelectionProcess;
import org.palladiosimulator.blockchainsystems.core.transaction.abstractions.TransactionSubmittedCallbackSubscriber;
import org.palladiosimulator.blockchainsystems.core.transaction.abstractions.TrxMemPool;

import java.util.Set;

public class BlockchainSystemNode extends BlockchainSimulationObject implements Taggable, TransactionSubmittedCallbackSubscriber {

    private final PropagationStrategy<Block> _blockPropagationStrategy;
    private final PropagationStrategy<Transaction> _transactionPropagationStrategy;
    private final NodeP2PNetworkInterface _networkInterface;
    private final double _resourcePower;
    private final MiningProcess _miningProcess;
    private final TransactionSelectionProcess _transactionSelectionProcess;
    private final Blockchain _blockchain;
    private final BlockValidator _blockValidator;
    private final TrxMemPool _trxMemPool;
    private final OrphanBlockPool _orphanBlockPool;
    private final BlockFactory _blockFactory;
    private final BlockchainSystemNodeBehavior _behavior;
    private final GeographicalRegion _geographicalRegion;
    private final Set<String> _tags;
    private final long _recoveryTimeoutDuration;

    private final BlockchainSystemNodeContext _context;
    
    private NodeMode _currentMode;
    private RecoveryStrategy _recoveryStrategy;
    private MessageDispatcher _messageDispatcher;

    public BlockchainSystemNode(
            String id,
            String name,
            PropagationStrategy<Block> blockPropagationStrategy,
            PropagationStrategy<Transaction> transactionPropagationStrategy,
            NodeP2PNetworkInterface networkInterface,
            double resourcePower,
            MiningProcess miningProcess,
            TransactionSelectionProcess transactionSelectionProcess,
            Blockchain blockchain,
            BlockValidator blockValidator,
            TrxMemPool trxMemPool,
            OrphanBlockPool orphanBlockPool,
            BlockFactory blockFactory,
            BlockchainSystemNodeBehavior behavior,
            GeographicalRegion geographicalRegion,
            Set<String> tags,
            long recoveryTimeoutDuration
    ) {
        super(id, name);
        _blockPropagationStrategy = blockPropagationStrategy;
        _transactionPropagationStrategy = transactionPropagationStrategy;
        _networkInterface = networkInterface;
        _resourcePower = resourcePower;
        _miningProcess = miningProcess;
        _transactionSelectionProcess = transactionSelectionProcess;
        _blockchain = blockchain;
        _blockValidator = blockValidator;
        _trxMemPool = trxMemPool;
        _orphanBlockPool = orphanBlockPool;
        _blockFactory = blockFactory;
        _behavior = behavior;
        _geographicalRegion = geographicalRegion;
        _tags = tags;
        _recoveryTimeoutDuration = recoveryTimeoutDuration;

        _context = new BlockchainSystemNodeContextImpl(
                id,
                _blockPropagationStrategy,
                _transactionPropagationStrategy,
                _networkInterface,
                _resourcePower,
                _miningProcess,
                _transactionSelectionProcess,
                _blockchain,
                _blockValidator,
                _trxMemPool,
                _orphanBlockPool,
                _blockFactory,
                _geographicalRegion
        );
        
        _currentMode = new NormalMode(_behavior);
    }

    @Override
    public void onInitialize() {
        _blockchain.initialize(getSimulationContext());
        _blockchain.initializeLogger(this);

        _transactionPropagationStrategy.setNetworkInterface(_networkInterface);
        _transactionPropagationStrategy.setBlockchainSystemNodeContext(_context);
        _transactionPropagationStrategy.setOnReceivedCallback(t -> _currentMode.onTransactionReceived(t, _context));
        _transactionPropagationStrategy.initialize(getSimulationContext());
        _transactionPropagationStrategy.initializeLogger(this);

        _blockPropagationStrategy.setNetworkInterface(_networkInterface);
        
        _recoveryStrategy = new BlocksFirstRecovery(_networkInterface, _context, _blockPropagationStrategy);
        _recoveryStrategy.setOnRecoveryCompletedCallback(() -> finishRecovery());
        _recoveryStrategy.setOnRecoveryTimeoutRequestedCallback((request) -> scheduleRecoveryTimeout(request));
        
        _messageDispatcher = new MessageDispatcher(_networkInterface);
        _messageDispatcher.setBlockPropagationStrategy(_blockPropagationStrategy);
        _messageDispatcher.setRecoveryStrategy(_recoveryStrategy);
        _messageDispatcher.setTransactionPropagationStrategy(_transactionPropagationStrategy);
        _messageDispatcher.setCrashStateSupplier(() -> isCrashed());
        _messageDispatcher.setRecoveryStateSupplier(() -> isRecovering());
        
        _blockPropagationStrategy.setBlockchainSystemNodeContext(_context);
        _blockPropagationStrategy.setOnReceivedCallback(b -> _currentMode.onBlockReceived(b, _context));
        _blockPropagationStrategy.initialize(getSimulationContext());
        _blockPropagationStrategy.initializeLogger(this);

        _blockValidator.setOnBlockValidatedCallback((block, isValid) -> _currentMode.onBlockValidated(block, isValid, _context));
        _blockValidator.initialize(getSimulationContext());
        _blockValidator.initializeLogger(this);

        // markKnown first: a node's own block is known before any echo of it can arrive
        _miningProcess.setOnBlockMinedCallback(b -> {
            _blockPropagationStrategy.markKnown(b);
            _behavior.onBlockMined(b, _context);
        });
        _miningProcess.setPreviousBlockSelectionCallback(() -> _behavior.onPreviousBlockSelection(_context));
        _miningProcess.setOnCreatingBlockCallback((blockMinedAt, prevHash) -> _behavior.onCreatingBlock(blockMinedAt, prevHash, _context));
        _miningProcess.initialize(getSimulationContext());
        _miningProcess.initializeLogger(this);

        _transactionSelectionProcess.initialize(getSimulationContext());
        _transactionSelectionProcess.initializeLogger(this);

        _trxMemPool.initialize(getSimulationContext());
        _trxMemPool.initializeLogger(this);

        _orphanBlockPool.initialize(getSimulationContext());
        _orphanBlockPool.initializeLogger(this);

        _behavior.initialize(getSimulationContext());
        _behavior.initializeLogger(this);
        _behavior.onNodeInitialized(_context);
    }

    @Override
    public void onCleanup() {
        _trxMemPool.cleanup();
        _orphanBlockPool.cleanup();
        _miningProcess.cleanup();
        _blockValidator.cleanup();
        _blockPropagationStrategy.cleanup();
        _blockchain.cleanup();
    }

    @Override
    public void dispatchEvent(Event event) {
    	
    	if (CrashEvent.EVENT_TYPE.equals(event.getEventType())) {
    		if(!(_currentMode instanceof NormalMode)) return;
    		
            CrashEvent crashEvent = (CrashEvent) event;
            crash();
            
            // Schedule the recovery event
            long recoveryTime = crashEvent.getOccurrenceTime() + crashEvent.getCrashDuration();
            RecoveryEvent recoveryEvent = new RecoveryEvent(recoveryTime, this);
            getSimulationContext().getEventCoordinator().raiseEvent(recoveryEvent);
            
        } else if (RecoveryEvent.EVENT_TYPE.equals(event.getEventType())) {
        	if(!(_currentMode instanceof CrashMode)) return;
    		recover();
    		
    	} else if (RecoveryTimeoutEvent.EVENT_TYPE.equals(event.getEventType())) {
    		if(!(_currentMode instanceof RecoveryMode)) return;
    		
    		RecoveryTimeoutEvent recoveryTimeoutEvent = (RecoveryTimeoutEvent) event;
			switch(recoveryTimeoutEvent.getTimeoutType()) {
    			case RecoveryTimeoutType.SYNC_RESPONSE -> {
    				/*System.out.println("[SYNC RECOVERY TIMEOUT] Node: " + this.getId()
    					    + " | Time: " +  getSimulationContext().getSystemClock().getCurrentTime());*/
    				_recoveryStrategy.handleSyncResponseTimeout(
    				        recoveryTimeoutEvent.getAttemptId()
    				);
    			}
    			case RecoveryTimeoutType.BLOCK_RESPONSE -> {
    				/*System.out.println("[BLOCK RECOVERY TIMEOUT] Node: " + this.getId()
    					    + " | Time: " +  getSimulationContext().getSystemClock().getCurrentTime());*/
    				_recoveryStrategy.handleBlockResponseTimeout(
    				        recoveryTimeoutEvent.getBlockHash(),
    				        recoveryTimeoutEvent.getAttemptId()
    				);
    			}
			}
    	}
    }
    
    
    private void crash() {
        _miningProcess.stopMining();
        _miningProcess.setIsMiningEnabled(false);
        _currentMode = new CrashMode();
        /*System.out.println("[CRASH] Node: " + this.getId()
        	    + " | Time: " + getSimulationContext().getSystemClock().getCurrentTime()
        	    + " | NormalMode -> CrashMode");*/
    }
    
    private void recover() {
    	_currentMode = new RecoveryMode(_recoveryStrategy, _behavior);
    	/*System.out.println("[RECOVERY] Node: " + this.getId()
	    + " | Time: " + getSimulationContext().getSystemClock().getCurrentTime()
	    + " | CrashMode -> RecoveryMode");*/
    	_recoveryStrategy.startRecovery();
    }
    
    private void finishRecovery() {
    	if(!(_currentMode instanceof RecoveryMode)) return;
    	/*System.out.println("[SYNC COMPLETED] Node: " + this.getId()
    		    + " | Time: " + getSimulationContext().getSystemClock().getCurrentTime());*/
    	_currentMode = new NormalMode(_behavior);
    	_miningProcess.setIsMiningEnabled(true);
    	_miningProcess.restartMining();
    }
    
    private void scheduleRecoveryTimeout(RecoveryTimeoutRequest request) {
    	long timeoutDuration = _recoveryTimeoutDuration;
    	long currentTime = getSimulationContext().getSystemClock().getCurrentTime();
    	RecoveryTimeoutEvent event = new RecoveryTimeoutEvent(
                this,
                currentTime + timeoutDuration,
                request.getTimeoutType(),
                request.getAttemptId(),
                request.getBlockHash()
        );
    	getSimulationContext().getEventCoordinator().raiseEvent(event);
    }
    
    public boolean isRecovering() {
    	return _currentMode instanceof RecoveryMode;
    }
 
    public boolean isCrashed() {
    	return _currentMode instanceof CrashMode;
    }
    

    @Override
    public boolean hasTag(String tag) {
        return _tags.contains(tag);
    }

    @Override
    public void onTransactionSubmitted(Transaction transaction) {
        if (!transaction.getRecipientId().equals(this.getId())) return;
        _behavior.onTransactionReceived(transaction, _context);
    }

    public double getResourcePower() { return _resourcePower; }
    public GeographicalRegion getGeographicalRegion() { return _geographicalRegion; }
    public Blockchain getBlockchain() { return _blockchain; }
    public PropagationStrategy<Block> getBlockPropagationStrategy() { return _blockPropagationStrategy; }
    public BlockchainSystemNodeBehavior getBehavior() { return _behavior; }
    public MiningProcess getMiningProcess() { return _miningProcess; }
    /** The node's context, as handed to its behaviour (AK_v2 B.3: switching the attacker to honest mining). */
    public BlockchainSystemNodeContext getContext() { return _context; }

}
