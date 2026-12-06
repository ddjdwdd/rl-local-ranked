"""Tiny RLBot v5 bot used by tests: steer encodes the packet frame number so the host can match replies."""
from rlbot import flat
from rlbot.managers import Bot


class Echo(Bot):
    def get_output(self, packet):
        return flat.ControllerState(throttle=1.0, steer=(packet.match_info.frame_num % 100) / 100.0)


if __name__ == "__main__":
    Echo("test/echo").run(wants_match_communications=False, wants_ball_predictions=False)
