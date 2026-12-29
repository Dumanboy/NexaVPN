package app.nexavpn.contracts

/**
 * Stable boundary for the future NexaVPN engine adapters.
 *
 * This contract intentionally contains no Android VpnService implementation.
 * All adapters must be orchestrated by the single VPN/TUN owner in the final app.
 */
enum class EngineOrigin {
    MLM_BASE,
    BRIDGE_DERIVED,
}

enum class Protocol {
    VLESS,
    VMESS,
    TROJAN,
    SHADOWSOCKS,
    HYSTERIA2,
    TUIC,
    WIREGUARD,
    AMNEZIA_WG,
    OPENVPN,
    WARP,
    MASQUE,
    PSIPHON,
    TOR,
    GEPh,
    FIREFOX,
    LANTERN,
}

data class EngineDescriptor(
    val id: String,
    val displayName: String,
    val origin: EngineOrigin,
    val protocols: Set<Protocol>,
    val minAndroidApi: Int = 24,
)

data class EngineRequest(
    val config: String? = null,
    val selectedCountry: String? = null,
    val selectedPackages: Set<String> = emptySet(),
)

data class ProbeResult(
    val reachable: Boolean,
    val latencyMs: Long? = null,
    val reason: String? = null,
)

data class EngineSession(
    val engineId: String,
    val sessionId: String,
)

interface VpnEngineAdapter {
    val descriptor: EngineDescriptor

    suspend fun probe(request: EngineRequest): ProbeResult

    /**
     * Starts the selected engine through the app's single VPN session coordinator.
     * Implementations must not start a second independent VpnService.
     */
    suspend fun connect(request: EngineRequest): EngineSession

    suspend fun disconnect(session: EngineSession)
}

class EngineRegistry(adapters: Collection<VpnEngineAdapter>) {
    private val byId: Map<String, VpnEngineAdapter>

    init {
        val duplicateIds = adapters
            .groupBy { it.descriptor.id }
            .filterValues { it.size > 1 }
            .keys

        require(duplicateIds.isEmpty()) {
            "Duplicate engine IDs: ${duplicateIds.sorted().joinToString()}"
        }

        byId = adapters.associateBy { it.descriptor.id }
    }

    fun all(): List<EngineDescriptor> =
        byId.values.map { it.descriptor }.sortedBy { it.id }

    fun find(id: String): VpnEngineAdapter? = byId[id]

    fun supportedOn(androidApi: Int): List<EngineDescriptor> =
        byId.values
            .map { it.descriptor }
            .filter { androidApi >= it.minAndroidApi }
            .sortedBy { it.id }
}
