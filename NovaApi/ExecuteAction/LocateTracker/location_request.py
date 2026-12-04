#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

import asyncio
import time

from Auth.fcm_receiver import FcmReceiver
from NovaApi.ExecuteAction.LocateTracker.decrypt_locations import decrypt_location_response_locations
from NovaApi.ExecuteAction.nbe_execute_action import create_action_request, serialize_action_request
from NovaApi.nova_request import nova_request
from NovaApi.scopes import NOVA_ACTION_API_SCOPE
from NovaApi.util import generate_random_uuid
from ProtoDecoders import DeviceUpdate_pb2
from ProtoDecoders.decoder import parse_device_update_protobuf
from example_data_provider import get_example_data

def create_location_request(canonic_device_id, fcm_registration_id, request_uuid):

    action_request = create_action_request(canonic_device_id, fcm_registration_id, request_uuid=request_uuid)

    # Shaped like the request the Find Hub web app sends (batchexecute rpcid SWJ22b): the requester is an
    # ANDROID_DEVICE and locateTracker is present but EMPTY. Since ~2026-12-01 12:20 UTC the previous shape
    # (requester SPOT_DEVICE, locateTracker with lastHighTrafficEnablingTime + contributorType) only gets the
    # tracker's own stale report back, no crowdsourced ones (issue #127). scope.type stays SPOT_DEVICE: that is
    # the tracker; requestMetadata.type is who is asking.
    action_request.requestMetadata.type = DeviceUpdate_pb2.DeviceType.ANDROID_DEVICE
    # SetInParent() makes the empty sub-message present; without it the request would carry no action at all.
    action_request.action.locateTracker.SetInParent()

    # Convert to hex string
    hex_payload = serialize_action_request(action_request)

    return hex_payload


def get_location_data_for_device(canonic_device_id, name):

    print(f"[LocationRequest] Requesting location data for {name}...")

    result = None
    request_uuid = generate_random_uuid()

    def handle_location_response(response):
        nonlocal result
        device_update = parse_device_update_protobuf(response)

        if device_update.fcmMetadata.requestUuid == request_uuid:
            print("[LocationRequest] Location request successful. Decrypting locations...")
            result = parse_device_update_protobuf(response)
            #print_device_update_protobuf(response)

    fcm_token = FcmReceiver().register_for_location_updates(handle_location_response)

    hex_payload = create_location_request(canonic_device_id, fcm_token, request_uuid)
    nova_request(NOVA_ACTION_API_SCOPE, hex_payload)

    while result is None:
        time.sleep(0.1)

    decrypt_location_response_locations(result)

if __name__ == '__main__':
    get_location_data_for_device(get_example_data("sample_canonic_device_id"), "Test")