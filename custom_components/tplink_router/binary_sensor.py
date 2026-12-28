from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from .const import DOMAIN
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .coordinator import TPLinkRouterCoordinator
from .utils import dsl_value
from .entity_ids import TPLinkStableObjectIdMixin, stable_object_id
from .port import find_port_status, update_port_items


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    tracked: set[int] = set()

    @callback
    def coordinator_updated():
        update_port_items(
            coordinator,
            async_add_entities,
            tracked,
            TPLinkRouterPortConnectivitySensor,
        )

    entry.async_on_unload(coordinator.async_add_listener(coordinator_updated))
    coordinator_updated()

    if coordinator.dsl_supported:
        async_add_entities([TPLinkRouterDSLConnectedSensor(coordinator)])


class TPLinkRouterPortConnectivitySensor(
    TPLinkStableObjectIdMixin, CoordinatorEntity[TPLinkRouterCoordinator], BinarySensorEntity
):
    """Ports share translation_key ``port_connectivity``; the port placeholder separates them."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TPLinkRouterCoordinator,
        port: int
    ) -> None:
        super().__init__(coordinator)

        self._port = port
        self._attr_device_info = coordinator.device_info
        self._attr_translation_placeholders = {"port": str(port)}
        self._stable_object_id = stable_object_id("port_connectivity", port=port)
        self.entity_description = BinarySensorEntityDescription(
            key=f"port_{port}_connectivity",
            translation_key="port_connectivity",
            device_class=BinarySensorDeviceClass.CONNECTIVITY,
            entity_category=EntityCategory.DIAGNOSTIC,
        )
        self._attr_unique_id = f"{coordinator.unique_id}_{DOMAIN}_{self.entity_description.key}"

    @property
    def _current_port_status(self):
        return find_port_status(self.coordinator, self._port)

    @property
    def is_on(self) -> bool | None:
        port_status = self._current_port_status
        if port_status is None:
            return None
        return port_status.link_up

    @property
    def available(self) -> bool:
        return super().available and self._current_port_status is not None


class TPLinkRouterDSLConnectedSensor(
    TPLinkStableObjectIdMixin, CoordinatorEntity[TPLinkRouterCoordinator], BinarySensorEntity
):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TPLinkRouterCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info
        self.entity_description = BinarySensorEntityDescription(
            key="dsl_connected",
            translation_key="dsl_connected",
            device_class=BinarySensorDeviceClass.CONNECTIVITY,
            entity_category=EntityCategory.DIAGNOSTIC,
        )
        self._attr_unique_id = f"{coordinator.unique_id}_{DOMAIN}_dsl_connected"

    @property
    def is_on(self) -> bool | None:
        status = dsl_value(self.coordinator.dsl_status, "is_up")
        if status is None:
            status = dsl_value(self.coordinator.dsl_status, "status", "connection_status")
        if status is None:
            return None
        if isinstance(status, bool):
            return status
        return str(status).strip().lower() in {"up", "connected", "online", "on", "true"}

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None
