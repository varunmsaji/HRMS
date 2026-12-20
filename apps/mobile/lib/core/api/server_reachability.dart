import 'package:flutter/foundation.dart';

/// What the app has actually observed about reaching the API, from the requests it makes.
///
/// This is deliberately not "is the phone online?". A phone can report a connection while the
/// server is unreachable, and the reverse is not possible to know without trying. So the signal is
/// the outcome of real requests:
///  - any HTTP response (even a 4xx/5xx) means the server was reached ([ServerReachability.reachable]);
///  - a request that got no response at all (connection failure or timeout, `NetworkError`) means
///    it was not ([ServerReachability.unreachable]).
/// A server that answers with an error is therefore *not* reported as offline.
///
/// No platform connectivity package is used: one reports whether a network interface is up, which
/// is the wrong question here and would need a new dependency (not approved for this phase).
enum ServerReachability { unknown, reachable, unreachable }

class ServerReachabilityTracker {
  ServerReachabilityTracker._();
  static final ServerReachabilityTracker instance = ServerReachabilityTracker._();

  /// Changes only when the state flips, so listeners are not rebuilt on every request.
  final ValueNotifier<ServerReachability> status = ValueNotifier(ServerReachability.unknown);

  DateTime? _lastSuccessAt;

  /// When a request last succeeded (2xx); null until one has. Never estimated.
  DateTime? get lastSuccessAt => _lastSuccessAt;

  /// The server answered. [success] is true for a 2xx.
  void recordResponse({required bool success, DateTime? now}) {
    if (success) _lastSuccessAt = now ?? DateTime.now();
    status.value = ServerReachability.reachable;
  }

  /// A request got no response (no connection, or it timed out).
  void recordNoResponse() => status.value = ServerReachability.unreachable;

  @visibleForTesting
  void reset() {
    _lastSuccessAt = null;
    status.value = ServerReachability.unknown;
  }
}
